# Thiết kế: lọc "vibe" lúc chọn + thống nhất tông lúc nạp cho Long BUD/FS (04/12/2026)

**Trạng thái:** thiết kế, chưa implement. PO duyệt hai lớp ngày 04/12: (1) lọc vibe bằng CLIP cục bộ lúc chọn ứng viên,
(2) thống nhất tông (chuyển màu thống kê + hạt + vignette + làm mềm) tính một lần lúc nạp. Cắm vào SAU nhánh
`feat/dpla-upscale` (worktree `../wt-dpla`, chưa merge): dùng lại `chunks_cache/models/`, `VIETNEU_MODEL_DIR`, mẫu
"thiếu torch/mô hình thì bỏ qua lớp, không ném", mẫu `spec["upscale"]` → `bridge._upscaled_media`.

Người implement đọc kèm: `docs/research/2026-12-02-director-rebalance-design.md`, `…-12-03-community-sources-integration-
design.md`, `hf_upscale.py` (nhánh dpla), skill `motion-scene-dev` (luật tất định).

Tên gọi trong tài liệu: **look** = cả hai lớp; **vibe** = lớp 1; **tone** = lớp 2.

## 0. Hiện trạng và số đo (máy Lead, 03/12)

| Chỗ | Hành vi hôm nay | Hệ quả |
|---|---|---|
| `hyperframes_bridge.HOUSE_GRADE` | Filter CSS theo kênh, nhưng `resolve_media` **chỉ trả nó cho stock theo query** (Pexels/Pixabay/ảnh stock). `local` (AI), `museum`, `commons`, `ext`, `openverse`, `pdvideo`, `asset` trả grade rỗng. | Hôm nay chỉ stock được chỉnh màu; AI và bảo tàng đi thẳng. Đây là gốc của cảm giác chắp vá. |
| `cine.grade` (warm/cold/night/dawn) | Lớp cảm xúc theo cảnh, do layout v2 đặt. | Giữ nguyên, không thuộc phạm vi. |
| `media_plan._public_still` | Nhận ứng viên ĐẦU TIÊN qua `_still_ok` (cỡ, ảnh dọc, dHash). | Chỗ cắm lọc vibe cho ảnh tĩnh cộng đồng. |
| `pexels_long.fetch` | Vòng ứng viên đã có "bỏ, lấy kế" (`has_visible_text`, id đã dùng). Chạy lúc `prepare` (trước render). | Chỗ cắm lọc vibe cho stock. |
| `.venv` | torch 2.8.0 (MPS có), **transformers 5.7.0**, numpy 2.3, Pillow 11.3, spandrel. Không có open_clip, cv2, skimage. | CLIP nạp bằng transformers: **không thêm gói**. Màu LAB tự viết bằng numpy. |
| ffmpeg 8.1.2 | Có `lut3d`, `noise` (có `all_seed`), `gblur`, `vignette`. | Clip chỉnh màu bằng LUT 3D sinh từ cùng một hàm numpy với ảnh tĩnh. |

### 0.1 Số đo màu (LAB, 40 asset mỗi nhóm, thu về 256 px)

| Nhóm | L | a | b | chroma | độ lệch giữa các asset (L / a / b) | gần đen trắng |
|---|---|---|---|---|---|---|
| AI FS (`ai_b*.png`, 3 tập c27/2027) | 27,2 | 3,9 | 6,5 | 12,6 | 7,7 / 3,1 / 5,3 | 0/40 |
| AI BUD (4 tập bw/nandiya) | 29,1 | 5,9 | 14,2 | 16,2 | 7,4 / 2,2 / 4,1 | 0/40 |
| Pexels ảnh | 38,7 | 2,2 | 4,3 | 12,6 | 19,8 / 5,0 / 8,9 | 4/40 |
| Pexels video (khung giây 2) | 41,0 | 0,5 | 4,9 | 11,4 | 19,2 / 5,8 / 9,2 | 6/40 |
| Commons | 51,1 | 2,5 | 7,3 | 13,2 | 14,1 / 7,9 / 9,2 | 4/40 |
| pdvideo (phim tư liệu) | 31,7 | −1,2 | 3,1 | 4,4 | 13,7 / 2,1 / 3,7 | 21/40 |

Đọc: ảnh AI của mỗi kênh rất đồng đều và tối, ấm. Nguồn cộng đồng sáng hơn 10–24 điểm L và lệch nhau gấp 2–3 lần.
Thử nguyên mẫu (Reinhard LAB, a/b 50 %, L 30 %, kẹp ±6) trên 96 asset trộn bốn nhóm, hướng về tham chiếu FS: độ lệch
giữa các asset giảm từ L 18,2 / a 6,3 / b 7,5 xuống 14,9 / 4,1 / 4,7 (a, b giảm khoảng 35 %). Nhìn tờ so sánh: thay đổi
nhẹ, không asset nào hỏng màu. Thời gian: 0,12–0,17 s cho ảnh 960 px, khoảng 0,4 s cho 1920×1080 (numpy, CPU).

Độ nét (phương sai Laplace như `hf_upscale.sharpness`, p10 / p50 / p90): AI FS 114 / 320 / 1658; Pexels 30 / 589 / 1927;
Commons 256 / 1388 / 3665; pdvideo 17 / 86 / 141.

### 0.2 Số đo CLIP (`openai/clip-vit-base-patch32` qua transformers 5.7, torch 2.8)

- **Bẫy MPS đã tái hiện:** nạp mô hình rồi `.to("mps")` cho điểm SAI hoàn toàn (cosine ảnh–chữ −0,03 thay vì 0,29 trên
  CPU). Nguyên nhân: trọng số `visual_projection` / `text_projection` nạp từ safetensors là tensor **không liền mạch**;
  `F.linear` trên MPS của torch 2.8 tính sai với trọng số như vậy (12 lớp transformer vẫn khớp CPU, cosine 1,0). Sửa:
  `for p in model.parameters(): p.data = p.data.contiguous()` TRƯỚC `.to("mps")`. Sau sửa: khớp CPU.
- Tốc độ sau sửa: mã hoá 64 ảnh 224 px mất 0,7–1,1 s trên MPS, 1,5 s trên CPU; 32 câu chữ 0,2 s; nạp mô hình 8 s.
  Giải mã ảnh mới là phần chậm: JPEG Pexels gốc 0,18 s/ảnh, khung clip qua ffmpeg 0,4 s/khung.
- Điểm thử với MỘT cặp câu (n = 32 mỗi nhóm; chỉ để biết cỡ số, chưa phải ngưỡng): margin `cos(ảnh, vibe FS) −
  cos(ảnh, phản vibe)` là +0,054 ở AI FS, −0,023 ở ảnh Pexels (trộn hai kênh), +0,038 ở Commons, +0,088 ở pdvideo.
  AI BUD với vibe BUD: +0,162.
- Hỏi thẳng "chùa Việt / Thái / Nhật / Trung / Ấn / nhà thờ" trên ảnh bất kỳ cho kết quả rải đều, vô nghĩa. Kết luận:
  kiểm văn hoá chỉ chạy khi **lời** nói tới đối tượng đó VÀ ảnh đúng là loại đối tượng đó (mục 3.4).
- Chưa đo SigLIP / bản LAION. Giao diện scorer không phụ thuộc mô hình (mục 3.1) để đổi sau.

## 1. Quyết định

| # | Quyết định | Lý do |
|---|---|---|
| D1 | Cờ bật nằm trong shotlist: `sl["look"]`. Không có khoá này thì mọi đường code y như hôm nay. | Plan đã fill/render giữ nguyên từng byte. |
| D2 | CLIP = `openai/clip-vit-base-patch32` (MIT, 151 M tham số, 605 MB), nạp bằng `transformers`, trọng số ghim sha256 trong `chunks_cache/models/clip-vit-base-patch32/`. | Không thêm gói; đã đo chạy được; đủ nhanh cả trên CPU. |
| D3 | Thiết bị: MPS nếu qua **tự kiểm khớp CPU**, không thì CPU. | Bẫy 0.2. CPU vẫn đủ ngân sách (mục 3.6). |
| D4 | Điểm vibe là **margin** (câu hợp trừ câu nghịch), không phải cosine trần. | Cosine trần của CLIP lệch theo loại ảnh; margin tách được nhóm trong số đo. |
| D5 | Lọc vibe ra mắt ở chế độ `shadow` (chấm, ghi, cảnh báo, không loại). Chỉ `enforce` sau khi có bộ nhãn và ngưỡng đã hiệu chỉnh. | Ngưỡng hôm nay chưa có cơ sở. |
| D6 | Tone = một hàm màu toàn cục `rgb → rgb` cho mỗi asset. Ảnh tĩnh áp bằng numpy; clip áp bằng LUT 3D `.cube` sinh từ CHÍNH hàm đó. | Một công thức cho cả hai loại; hàm toàn cục giao hoán với cắt khung / đổi cỡ. |
| D7 | Bản đã chỉnh là file dẫn xuất trong `chunks_cache/tone/…`, khoá theo sha256 nguồn. Plan vẫn trỏ file gốc + khoá `"tone"`. | `stock_sha256`, `<clip>.src.json`, `have_names`, dHash, sổ cái đều tính trên file gốc, không đổi. |
| D8 | Media có `tone` thì bridge KHÔNG trả `HOUSE_GRADE` nữa (trừ khi spec có `treatment` viết tay). | Tránh chỉnh màu hai lần (sepia CSS chồng lên LAB). |
| D9 | Hạt nướng vào file dẫn xuất (ảnh: tĩnh, có seed; clip: `noise` theo thời gian, có seed). **Vignette không nướng vào ảnh tĩnh** mà là một lớp CSS tĩnh trên khung media. Xem câu hỏi PO 1. | Vignette nướng sẵn sẽ lệch tâm khi reuse cắt khung (`REUSE_CROPS` zoom 0,5–0,7), pano lia, layout `pinned`/`polaroid`. |
| D10 | dHash tính trên file GỐC như hôm nay. | Tone là ánh xạ toàn cục + hạt mịn nên dHash 9×8 gần như không đổi; khoá cache ổn định qua các phiên bản tone. |
| D11 | Khối "ký ức" do đạo diễn chọn trong `shotlist.rebalance` (hàm thuần, theo lời), `fill` xác nhận bằng số đo đen trắng thật rồi mới gắn `tone_mode`. | Đen trắng thật chỉ biết sau khi tải. |

## 2. Dữ liệu và cấu hình

### 2.1 `sl["look"]` (shotlist, thêm vào `library/schema/shotlist.json` như khoá tuỳ chọn)

```json
"look": {"v": 1, "profile": "fs", "tone": "fs.1", "vibe": "fs.1", "vibe_mode": "shadow",
         "memory": [{"id": 1, "beats": [41, 42, 43]}]}
```

- `profile`: `fs` | `bud` | `bud_ancient` (= `shotlist.rebalance_profile`).
- `tone`, `vibe`: id trong `library/look/profiles.json`. `null` = tắt lớp đó cho tập này.
- `vibe_mode`: chép từ profile lúc bật; `fill` đọc ở đây (đổi cấu hình sau không đổi hành vi của tập đã bật).
- `memory`: do `rebalance` ghi (mục 4.5).

Ai ghi: `media_plan.py shotlist --write` thêm `look` khi `RC.LOOK_NEW_SHOTLISTS` là True (mặc định **False** ở cả hai PR,
bật sau khi PO xem tập mẫu). Bật/tắt tay cho một tập: `media_plan.py look <pid> --on|--off [--tone ID] [--vibe ID]
--write` (lệnh mới; `--on` cũng đóng dấu `tone` cho media đã có, `--off` gỡ `look` và mọi khoá `tone*`).
`shotlist.build` KHÔNG tự thêm (golden của build không đổi).

### 2.2 Khoá mới trên media spec của plan (chỉ khi `sl.look.tone` có)

| Khoá | Giá trị | Ai ghi |
|---|---|---|
| `tone` | id, ví dụ `"fs.1"` | `fill` (mọi media đủ điều kiện, mục 4.2) |
| `tone_mode` | `"std"` (mặc định, không ghi) \| `"gentle"` \| `"sepia"` \| `"memory"` | `fill` (bước `assign_tone_modes`) |
| `memory` | `{"id": 1, "pos": 0, "n": 3}` | `fill`, chỉ shot trong khối ký ức |
| `vibe` | `{"s": 0.041, "v": "pass"}` chỉ ghi khi `v` là `warn` | `fill`; cổng đọc |

Không khoá nào trong số này có trong plan cũ. Bridge chỉ đọc `tone`, `tone_mode`.

### 2.3 `library/look/profiles.json` (file mới, trong git, chỉ thêm không sửa id đã phát hành)

```json
{
 "tone": {
  "fs.1": {"algo": 1, "channel": "fs",
           "ref": {"mean": [27.2, 3.9, 6.5], "std": [22.2, 6.7, 11.2], "n": 40, "from": "AI FS c27/2027, đo 03/12"},
           "strength": {"L": 0.30, "ab": 0.50}, "gentle": {"L": 0.15, "ab": 0.25},
           "clamp": {"shift": 6.0, "scale": [0.85, 1.15], "gentle_shift": 3.0, "gentle_scale": [0.95, 1.05]},
           "mono": {"chroma_mean": 4.0, "chroma_p95": 8.0},
           "sepia": {"ab": [3.0, 9.0], "amount": 0.8, "keep": 0.3},
           "memory": {"ab": [1.5, 4.5], "amount": 0.8, "keep": 0.0, "grain": 4.0, "vignette": 0.34},
           "grain": {"sigma": 2.5, "clip_sigma": 5},
           "soften": {"sources": ["pexels", "pixabay", "coverr"], "above": 1500, "max_radius": 1.2},
           "vignette": 0.22},
  "bud.1": {"…": "như trên", "ref": {"mean": [29.1, 5.9, 14.2], "std": [18.8, 5.7, 9.8]},
            "sepia": {"ab": [4.0, 11.0], "amount": 0.8, "keep": 0.3}}
 },
 "vibe": {
  "fs.1": {"model": "clip-vit-b32-openai", "mode": "shadow", "calibrated": null,
           "pos": ["a quiet traditional Vietnamese home at dusk, warm lamplight, wooden furniture",
                   "old East Asian almanac pages, ink and aged paper, muted warm tones",
                   "a calm Vietnamese village or old town street, soft natural light, documentary photo",
                   "antique Asian objects on a wooden table, incense smoke, dark indigo and warm gold"],
           "neg": ["a bright glossy corporate stock photo, office, business people",
                   "neon city nightlife, saturated teal and orange, advertisement",
                   "a cartoon, 3d render, clip art, infographic with text",
                   "a western suburban home interior, modern minimal design"],
           "reject_below": -0.06, "warn_below": -0.01, "beat_floor": null, "opening_strict": true,
           "culture": ["worship_vn", "dress_vn"]},
  "bud.1": {"pos": ["a serene Buddhist temple interior, soft warm candlelight, contemplative",
                    "an ancient Buddhist statue or relief, stone or bronze, museum photograph",
                    "a monk walking in a quiet forest monastery at dawn, mist",
                    "lotus pond in soft morning light, calm"],
            "neg": ["a crowded tourist attraction, selfie, bright midday sun",
                    "a bright glossy corporate stock photo, office, business people",
                    "nightlife, party, neon lights", "a cartoon, 3d render, clip art, infographic with text"],
            "culture": []},
  "bud_ancient.1": {"pos": ["ancient Indian stone relief of the Buddha's life, Gandhara or Ajanta",
                            "an ancient Indian landscape, river plain, banyan tree, no modern objects",
                            "Indian miniature painting, muted earth pigments", "ancient stupa at dawn"],
                    "neg": ["a modern city street with cars", "a bright glossy stock photo of tourists",
                            "East Asian neon signage", "a cartoon, 3d render, clip art"], "culture": []}
 },
 "culture": {
  "worship_vn": {"when": "chua|ngoi chua|dinh lang|den tho|mieu|cong tam quan|gac chuong",
                 "gate": ["a temple, pagoda or shrine building"], "gate_vs": ["a landscape", "an object", "a person"],
                 "expect": ["a Vietnamese Buddhist pagoda with dark curved tiled roof",
                            "a Vietnamese village communal house (dinh)"],
                 "hard": {"th": ["a Thai Buddhist temple with golden spires"],
                          "jp": ["a Japanese temple or Shinto shrine with torii"],
                          "in": ["a Hindu temple in India"], "kh": ["a Khmer stone temple like Angkor"],
                          "west": ["a European church or cathedral"]},
                 "soft": {"cn": ["a Chinese temple with red walls and yellow glazed roof"]},
                 "gate_margin": 0.03, "reject_p": 0.60, "reject_gap": 0.35, "warn_gap": 0.10},
  "dress_vn": {"when": "ao dai|non la|ao tu than|khan xep|ba ba",
               "gate": ["people wearing traditional clothing"], "gate_vs": ["a landscape", "an object", "a building"],
               "expect": ["Vietnamese people wearing ao dai or conical hats"],
               "hard": {"jp": ["Japanese people wearing kimono"], "kr": ["Korean people wearing hanbok"],
                        "in": ["Indian people wearing sari"]},
               "soft": {"cn": ["Chinese people wearing hanfu or qipao"]},
               "gate_margin": 0.03, "reject_p": 0.60, "reject_gap": 0.35, "warn_gap": 0.10}
 }
}
```

Số ngưỡng trong `vibe` và `culture` là **giá trị khởi đầu chưa hiệu chỉnh** (D5). `ref` của tone lấy từ bảng 0.1; lệnh
`look_calibrate.py tone-ref` (mục 6.1) tính lại khi cần và in ra để người sửa file, không tự ghi.

### 2.4 `tools/long/rebalance_config.py` (thêm, không sửa dòng cũ)

```python
# ---------------- look: lọc vibe + thống nhất tông (thiết kế 04/12) ----------------
LOOK_NEW_SHOTLISTS = False        # True: `shotlist --write` thêm sl["look"] cho shotlist MỚI
LOOK_PROFILES_FILE = "library/look/profiles.json"
LOOK_DEFAULT = {"fs": {"tone": "fs.1", "vibe": "fs.1"}, "bud": {"tone": "bud.1", "vibe": "bud.1"},
                "bud_ancient": {"tone": "bud.1", "vibe": "bud_ancient.1"}}
LOOK_MAX_FETCH_PER_BEAT = 5       # thay PUBLIC_MAX_FETCH_PER_BEAT (3) khi vibe ở chế độ enforce
LOOK_TONE_SKIP_KINDS = ("asset",)                 # sơ đồ ngũ hành: màu là thông tin
LOOK_GENTLE = {"bud": ("CHAR", "INSERT", "SYMBOL"), "bud_ancient": ("CHAR", "INSERT", "SYMBOL")}   # vai → tone_mode gentle khi nguồn là bảo tàng
LOOK_GENTLE_KINDS = ("museum", "commons", "ext", "openverse")
LOOK_ARCHIVAL_KINDS = ("pdvideo", "museum", "commons", "ext", "openverse")   # chỉ nhóm này được coi là "tư liệu đen trắng"
MEMORY_CUES = r"ngay xua|thuo|xua kia|hoi ay|nam 1[89]\d\d|thoi phap thuoc|ong ba ta|co nhan|tuong truyen|doi truoc|the ky truoc"
MEMORY_BLOCK_MIN, MEMORY_BLOCK_MAX = 2, 3
MEMORY_SECONDS_PER_BLOCK = 600    # tối đa 1 khối / 10 phút
MEMORY_MIN_GAP_S = 180
MEMORY_ROLES = ("ESTAB", "PLACE", "BREATH", "SYMBOL", "INSERT")
OPENING_ARCHIVAL_MIN_H = 720      # 0–40 s: phim tư liệu phải ≥ 720 dòng gốc và có màu
```

## 3. Lớp 1: lọc vibe

### 3.1 Module `hf_vibe.py` (gốc repo, cạnh `hf_upscale.py`)

```python
MODEL_DIR = Path(os.environ.get("VIETNEU_MODEL_DIR") or ROOT / "chunks_cache" / "models")   # như hf_upscale
MODEL = {"tag": "clip-vit-b32-openai", "dir": "clip-vit-base-patch32", "licence": "MIT",
         "base": "https://huggingface.co/openai/clip-vit-base-patch32/resolve/",
         "files": {   # tên: (revision, sha256, bytes)
           "model.safetensors": ("c237dc49a33fc61debc9276459120b7eac67e7ef", "99d28a652e6ec46629ab7047a0ac82c69b1fe11e0ce672c43af65d3a9a3fc05d", 605157884),
           "config.json": ("3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268", "b575ef3c36f2a057fa19e221650105052d61cc9c1a972ec15019c6261ec98770", 4186),
           "preprocessor_config.json": ("3d74acf9…", "910e70b3956ac9879ebc90b22fb3bc8a75b6a0677814500101a4c072bd7857bd", 316),
           "tokenizer.json": ("3d74acf9…", "b556ac8c99757ffb677208af34bc8c6721572114111a6e0aaf5fa69ff0b8d842", 2224041),
           "tokenizer_config.json": ("3d74acf9…", "34b7336e4bee12e0a9730eaf5189f582ef3c3eea5027f65730e5717256755aad", 592),
           "vocab.json": ("3d74acf9…", "5047b556ce86ccaf6aa22b3ffccfc52d391ea4accdab9c2f2407da5b742d4363", 862328),
           "merges.txt": ("3d74acf9…", "f526393189112391ce6f9795d4695f704121ce452c3aad1f5335cc41337eba85", 524657),
           "special_tokens_map.json": ("3d74acf9…", "f8c0d6c39aee3f8431078ef6646567b0aba7f2246e9c54b8b99d55c22b707cbf", 389)}}
SCORER = None      # test: object có embed_images(list[PIL]) -> ndarray[n,d], embed_texts(list[str]) -> ndarray[n,d] (đã chuẩn hoá)
_STATE: dict = {}  # {"model", "proc", "device", "error"}

def weights_dir(download: bool = True) -> Path | None      # tải bằng urllib, kiểm sha256 từng file; sai → đổi tên .bad, None
def available() -> bool                                    # SCORER có, hoặc transformers + torch + trọng số + tự kiểm đạt
def embed_file(path: Path, *, frames: int = 3) -> "np.ndarray | None"   # ảnh: 1 vector; clip: trung bình chuẩn hoá của 3 khung 20/50/80 %; có cache
def embed_texts(texts: list[str]) -> "np.ndarray"          # cache theo sha1(tag + text)
def vibe(path: Path, profile_id: str) -> dict | None       # {"s": margin, "pos": .., "neg": ..}
def beat(path: Path, text_en: str) -> float | None         # cosine ảnh–chữ
def culture(path: Path, text_vi_folded: str, set_ids: list[str]) -> dict | None   # mục 3.4
def verdict(path: Path, *, profile_id: str, text_vi: str = "", text_en: str = "", opening: bool = False) -> dict
    # {"v": "pass"|"warn"|"reject"|"skip", "s": float|None, "why": str, "culture": {...}|None}
```

Luật của module (như `hf_upscale`): mọi hàm công khai **không bao giờ ném**; thiếu transformers / torch / trọng số / lỗi
bất kỳ → `available()` False, `verdict` trả `{"v": "skip"}`. `skip` luôn được coi là đạt.

Nạp mô hình (`_model()`), theo đúng thứ tự:

1. `CLIPModel.from_pretrained(weights_dir(), local_files_only=True).eval()`; `CLIPProcessor` tương tự. Không gọi mạng HF
   (`HF_HUB_OFFLINE=1` trong tiến trình).
2. `for p in model.parameters(): p.data = p.data.contiguous()` (bẫy 0.2, bắt buộc, có chú thích trỏ về tài liệu này).
3. Chọn thiết bị: MPS → CUDA → CPU. Nếu không phải CPU: **tự kiểm**: mã hoá 4 ảnh tổng hợp cố định (gradient có seed)
   và 2 câu cố định trên CPU, rồi trên thiết bị; mọi cosine CPU-so-thiết-bị phải ≥ 0,999. Không đạt → ở lại CPU, ghi
   `_STATE["error"] = "mps_mismatch"`, in một dòng cảnh báo.
4. `get_image_features` / `get_text_features` trả tensor ở transformers 4.x nhưng trả `BaseModelOutputWithPooling` ở 5.7
   (`pooler_output` đã qua projection, đã kiểm khớp `logits_per_image`). Viết `o if torch.is_tensor(o) else
   o.pooler_output`.
5. Lô 32 ảnh; ảnh mở bằng `Image.draft("RGB", (448, 448))` rồi `thumbnail(448)` trước khi đưa processor (JPEG 6000 px
   giải mã nhanh hơn nhiều).

### 3.2 Cache

- Vector ảnh: `chunks_cache/vibe/<tag>/<sha[:2]>/<sha256 của file>.npy`, float16, 512 số (1 KB). Khoá là **sha256 nội
  dung file gốc**, nên đổi câu vibe hay ngưỡng không phải mã hoá lại ảnh.
- Vector chữ: `chunks_cache/vibe/<tag>/text/<sha1>.npy`.
- Thêm `chunks_cache/vibe` vào `hf_cleanup` với luật như cache stock (không dùng 45 ngày thì dọn; `embed_file` gọi
  `os.utime`). Mất cache chỉ tốn thời gian tính lại.

### 3.3 Công thức

- `P = chuẩn hoá(trung bình các vector pos)`, `N` tương tự. `s = cos(ảnh, P) − cos(ảnh, N)`.
- Phán quyết vibe: `s < reject_below` → `reject`; `s < warn_below` → `warn`; còn lại `pass`.
- `opening` (câu bắt đầu trước `RC.OPENING_S`) và `opening_strict`: dải `warn` thành `reject`.
- `vibe_mode == "shadow"`: phán quyết vẫn tính và in, nhưng `reject` hạ thành `warn` trước khi trả về người gọi.
- Điểm theo beat: `beat_floor` mặc định `null` (không dùng để loại). Chữ dùng cho beat, theo thứ tự có gì dùng nấy:
  `beat["shot_en"]` → truy vấn EN đã tìm ra ứng viên (từ `PUBLIC_THEMES` / `PUBLIC_QUERIES` / `beat_query`) →
  `bible.world_en`. Không đưa lời tiếng Việt vào CLIP (mô hình chỉ hiểu tiếng Anh). Ở PR này điểm beat chỉ được ghi vào
  log hiệu chỉnh; có số liệu rồi mới quyết định `beat_floor`.

### 3.4 Lệch văn hoá (chỉ profile có `culture` khác rỗng; khởi đầu chỉ FS)

Với mỗi bộ trong `profile.culture`:

1. **Lời có nhắc không:** `re.search(set["when"], fold(lời của beat))`. Không khớp → bỏ qua bộ này.
2. **Ảnh có đúng loại không:** `cos(ảnh, gate) − max cos(ảnh, gate_vs) ≥ gate_margin`. Không → bỏ qua (ảnh la bàn cho
   câu có chữ "chùa" không bị xét).
3. **Phân loại:** softmax(100 × cosine) trên nhãn `expect ∪ hard ∪ soft` (mỗi nhãn lấy max trên các câu của nó).
   `p_e` = xác suất nhãn expect, `p_o`, `o` = nhãn khác cao nhất.
4. Phán quyết: `o` thuộc `hard` và `p_o ≥ reject_p` và `p_o − p_e ≥ reject_gap` → `reject`. `p_o − p_e ≥ warn_gap` (kể cả
   `o` thuộc `soft`) → `warn`, giữ ảnh. Còn lại `pass`.

Nhãn `soft` (Trung Hoa) không bao giờ loại: kiến trúc và y phục cùng dòng, CLIP B/32 không tách nổi. Ứng viên từ
**catalog tuyển tay** (`_catalog`) và asset có `lock` không bao giờ bị loại, chỉ cảnh báo. Ảnh Japan Search tìm theo chủ
đề (bát quái, con giáp) không dính vì lời của các beat đó không khớp `when`.

### 3.5 Chỗ cắm

| Nguồn | Chỗ | Hành vi khi `reject` |
|---|---|---|
| Ảnh tĩnh cộng đồng online | `media_plan._public_still`: sau `_prefetch`, **trước** `_still_ok` (để dHash của ảnh bị loại không vào `hashes`). Gọi `_vibe_gate(path, beat, text, q, ctx)`; `ctx["look"]` do `Realiser._public` truyền (None = không gọi). Bản phóng 2× chấm trên ảnh gốc. | `rejected.add(ref)`, sang ứng viên kế. Trần tải thử: `LOOK_MAX_FETCH_PER_BEAT` khi enforce. Hết ứng viên → `community_miss` về AI như #617. |
| Catalog tuyển tay | `resolve_public` sau `_catalog` | Không loại. `warn` ghi vào spec. |
| Stock Pexels/Pixabay (ảnh, clip) | `pexels_long.fetch` và `hf_stockvideo.fetch`: cạnh `has_visible_text`, cả vòng cache lẫn vòng mạng. Hook module `pexels_long.VIBE = None` (callable(path, kind, query) → bool); `prepare(row, …, look=None)` đặt hook trong lượt gọi rồi gỡ. `hf_batch_render` truyền `look=sl.get("look")` ở chỗ đang truyền `stock_order`. | `continue` sang ứng viên kế (vòng sẵn có). |
| pdvideo online / Open Beelden | `Realiser._public`: khi có look, gọi `hf_pdvideo.fetch` ngay lúc fill (cắt đoạn, có cache), chấm 3 khung. | PR 2: chỉ `warn` (đa số đã tuyển tay hoặc truy vấn hẹp). |
| Ảnh AI (`ai_bNNN`) | `media_plan check` | Không bao giờ loại. In ảnh có `s < warn_below` để Lead xem. |
| DATA / KEY / QUOTE / CHAPTER, cảnh HF, `kind: asset`, thumbnail | Không chấm. | |

`media_plan.VIBE = None` (callable(path, beat, text, text_en, opening) → dict) là hook test, cùng kiểu `PREFETCH`,
`UPSCALE`.

### 3.6 Ngân sách thời gian cho một tập 30 phút

Khoảng 300 beat; nhóm cộng đồng tối đa khoảng 60 % (trần `community_1204`) ≈ 180 beat; mỗi beat chấm 1–5 ứng viên.
Trường hợp xấu 900 ảnh: mã hoá 15 s (MPS) hoặc 22 s (CPU); giải mã có `draft` khoảng 30–60 s; 40 clip × 3 khung ffmpeg
khoảng 50 s; chữ dưới 2 s; nạp mô hình 8 s. Tổng **dưới 3 phút**, nhỏ so với thời gian tải thử qua mạng. Chạy lại `fill`
gần như không tốn (cache theo sha256).

## 4. Lớp 2: thống nhất tông

### 4.1 Module `hf_tone.py` (gốc repo; chỉ numpy + Pillow + ffmpeg, không torch)

```python
CACHE = ROOT / "chunks_cache" / "tone"
ALGO = 1
RUN_FFMPEG = None      # test: callable(cmd: list[str]) -> int

def profile(tone_id: str) -> dict                           # đọc profiles.json; id lạ → ValueError
def rgb_to_lab(a) / lab_to_rgb(a)                           # float32, D65, tự viết (không skimage)
def measure(path: Path) -> dict | None
    # ảnh: thu 256 px; clip: trung vị của 5 khung 10/30/50/70/90 %.
    # → {"mean":[L,a,b], "std":[..], "chroma_mean":x, "chroma_p95":x, "mono":bool, "sharp":x, "w":, "h":, "kind":"image"|"video"}
def params(stats: dict, prof: dict, mode: str, source: str) -> dict
    # → {"algo":1,"mode":..,"shift":[dL,da,db],"scale":[sL,sa,sb],"mu":[..],"tint":[a,b,amount,keep]|None,
    #    "soften":radius|0,"grain":sigma,"seed":int}
def apply_array(rgb_uint8, p: dict) -> "np.ndarray"         # hàm màu toàn cục THUẦN (không hạt, không blur)
def derived_path(src_sha: str, tone_id: str, mode: str, ext: str) -> Path
    # chunks_cache/tone/<tone_id>/<sha[:2]>/<sha>_<mode>.<jpg|mp4>  (+ .json cạnh nó)
def ensure(src: Path, tone_id: str, *, mode: str = "std", source: str = "") -> Path | None
    # có cache đúng src_sha256 + tone_id + mode + ALGO → trả luôn (os.utime). Không thì tính, ghi, trả. Lỗi → None. Không ném.
def with_edit(credit, out: Path, meta: dict)                # như hf_upscale.with_edit (mục 5.2)
def for_render(src: Path, credit, media: dict, source: str = "")   # bridge: (đường dẫn dùng, credit)
```

**Công thức màu (`params` + `apply_array`), mode `std`:**

- `shift_c = kẹp(k_c × (ref.mean_c − mu_c), ±clamp.shift)` với `k_L = strength.L`, `k_a = k_b = strength.ab`.
- `scale_c = kẹp(1 + k_c × (ref.std_c / max(std_c, 1e-3) − 1), clamp.scale)`.
- `out_c = (x_c − mu_c) × scale_c + mu_c + shift_c`, rồi về sRGB, kẹp 0–255.
- Asset có `chroma_mean < 4` nhưng KHÔNG thuộc nhóm tư liệu (ảnh đêm, sương của Pexels): `scale_a = scale_b = 1` (không
  khuếch đại nhiễu màu), chỉ dịch.

**Mode `gentle`** (mục 4.3): dùng `strength = gentle`, kẹp `gentle_shift`, `gentle_scale`; không làm mềm; hạt `sigma × 0,6`.

**Mode `sepia`** (đen trắng lẻ): `a, b ← keep × (a, b) + w(L) × amount × sepia.ab`, với `w(L) = kẹp(1 − |L − 50| / 50, 0, 1)`
(nhuộm vùng trung tính nhiều, giữ đen và trắng sạch). L: chỉ dịch `kẹp(k_L × ΔL, ±shift)`, không đổi tương phản.

**Mode `memory`** (khối ký ức): như sepia nhưng dùng khối `memory` của profile (nhuộm bằng nửa sepia, `keep = 0` để mọi
shot trong khối cùng một sắc đơn), hạt `memory.grain`, vignette `memory.vignette`.

**Hạt (ảnh tĩnh):** nhiễu Gauss đơn sắc, cộng đều ba kênh, `sigma` theo thang 0–255, sinh ở lưới "tương đương 1080 dòng"
(`cell = max(1, round(h / 1080))` px rồi phóng nearest) để cỡ hạt như nhau ở ảnh 1080p và 4K. `seed = int(sha256 nguồn[:8], 16)`
→ cùng nguồn + cùng tham số cho ra **cùng byte**.

**Làm mềm:** chỉ nguồn trong `soften.sources` và `sharp > soften.above`: `radius = min(max_radius, 0,5 + 0,6 ×
log2(sharp / above))` px ở thang 1080 dòng. Ảnh bảo tàng không bao giờ làm mềm (chi tiết là nội dung). Phim tư liệu
không làm mềm.

**Ghi ảnh:** JPEG chất lượng 95, `subsampling=0`. Ảnh AI nguồn PNG cũng ra JPEG (bridge đằng nào cũng lưu lại JPEG 92).

**Clip:** `measure` → `params` → sinh LUT 33³ bằng `apply_array` trên lưới đồng nhất, ghi `<sha>_<mode>.cube` → một lệnh:

```
ffmpeg -v error -y -i SRC -an -vf "lut3d=file=X.cube:interp=tetrahedral[,gblur=sigma=R],noise=c0s=G:c0f=t:all_seed=SEED,format=yuv420p"
       -c:v libx264 -preset medium -crf 18 -movflags +faststart OUT.part.mp4
```

`G = grain.clip_sigma` (mode memory: 8). Không đổi cỡ, fps, thời lượng. Vignette cho clip cũng đi lớp CSS (D9), không nằm
trong lệnh này. Clip Pexels 7,5 s 1080p mã hoá lại khoảng 3–6 s; một tập có 30–60 clip nên tốn thêm 2–5 phút, trả một lần.

**Sidecar `.json`:** `{"algo", "tone", "mode", "src", "src_sha256", "sha256", "stats_before", "stats_after", "params",
"seconds", "w", "h"}`. `stats_after` đo lại trên kết quả (cổng 6.3 đọc).

### 4.2 Asset nào được đóng dấu `tone` (hàm `media_plan.stamp_tone(row, sl) -> bool`, cuối `fill_from_shotlist` khi có `sl.look.tone`)

| Media | Đóng dấu | Ghi chú |
|---|---|---|
| `kind: local` ảnh AI, pano, clip AI (Flow/Gemini/Grok) | có | Ảnh AI gần tham chiếu nên gần như chỉ thêm hạt. Tone áp lên ảnh gốc TRƯỚC `_frame_local_image` (cắt khung reuse dùng chung một bản đã chỉnh). |
| `museum`, `commons`, `ext`, `openverse` | có | `tone_mode` theo 4.3. |
| `pdvideo` | có | `sepia` / `memory` nếu đo là đen trắng. |
| stock `provider: pexels` (ảnh, clip, mọi nhà) | có | File chỉ có sau `prepare`; `prepare` gọi `hf_tone.ensure` ngay sau khi đóng băng. |
| `kind: asset` (thư viện biểu tượng) | **không** | Màu ngũ hành là thông tin. |
| spec có `treatment` viết tay hoặc `"tone": false` | **không** | Lối thoát cho Lead. `stamp_tone` không ghi đè `tone: false`. |
| `visuals` (cảnh HF, chữ, sơ đồ), `chapter_bg`, thumbnail | **không** | `chapter_bg` vẫn trỏ ảnh gốc (longform.js đã làm mờ + tối). Thumbnail là pipeline khác. |
| `cuts` trong spec | có, từng shot | |

`stamp_tone` là idempotent; chỉ ghi khi giá trị khác. Ngay sau đó `fill` gọi `hf_tone.ensure` cho mọi file đã có trên
đĩa (in tiến độ), để lúc render chỉ còn tra cache.

### 4.3 Tôn trọng tượng Phật và hiện vật

- `tone_mode = "gentle"` khi profile có trong `LOOK_GENTLE`, vai của beat nằm trong danh sách và `kind` thuộc
  `LOOK_GENTLE_KINDS`. Thêm: nếu `hf_vibe.available()`, mọi ảnh cộng đồng của BUD có `cos(ảnh, "a Buddha statue or
  Buddhist painting") − cos(ảnh, "a landscape")` ≥ 0,05 cũng `gentle`, bất kể vai.
- `gentle` không bao giờ thành `memory`. Ảnh tượng đen trắng: `sepia` với `amount × 0,5`.
- Không mode nào xoay sắc độ, đảo màu, hay hạ độ bão hoà dưới `scale` 0,85 (gentle 0,95). `FORBIDDEN_TREATMENT` giữ
  nguyên và vẫn áp cho `treatment` viết tay.
- Test bất biến: ảnh vàng đồng (L 55, a 8, b 45) qua `bud.1` mode gentle: góc sắc độ lệch < 6°, chroma giảm < 10 %.

### 4.4 Bridge (`hyperframes_bridge.resolve_media`)

```python
def _toned_media(src: Path, credit, media: dict, source: str = ""):
    """Plan có `"tone": "<id>"` (media_plan fill, PO 04/12) -> bản đã chỉnh của hf_tone + Credit ghi edit; không có khoá -> y nguyên."""
    if not (media or {}).get("tone"):
        return src, credit
    import hf_tone  # noqa: PLC0415
    return hf_tone.for_render(Path(src), credit, media, source)
```

- Gọi ở MỌI nhánh, ngay sau `_upscaled_media` (thứ tự bắt buộc: phóng to → tone; hạt phải vào sau Real-ESRGAN), trước
  `_shrink_image` / `_frame_local_image` / `shutil.copy2`: `local` (ảnh và clip), `museum`, `ext`, `openverse`, `commons`,
  `pdvideo`, nhánh `provider == "pexels"` (sau `frozen_asset`), không ở nhánh `asset`.
- `for_render` không tính được (cache bị dọn và thiếu numpy/ffmpeg) → file gốc + một dòng cảnh báo stderr, không ném.
- **Grade:** nhánh stock: `grade = treatment or ("" if media.get("tone") else HOUSE_GRADE.get(domain, ""))`. Các nhánh
  khác vốn đã trả rỗng. Plan không có `tone`: không đổi một ký tự.
- **Vignette (D9):** khi spec có `tone`, phần tử bọc media nhận `data-look-vig="0.22"` (số từ profile; mode memory 0,34).
  CSS thêm vào style Long (một luật, tĩnh):
  `[data-look-vig]::after{content:"";position:absolute;inset:0;pointer-events:none;background:radial-gradient(ellipse at
  center,transparent 55%,rgba(0,0,0,var(--vig)) 100%)}` với `--vig` đặt inline. Chỉ layout `full`, `depth`, `split`,
  `split_r`; không đặt cho `card3d`, `polaroid`, `pinned`. Không có JS, không có thời gian → không đụng luật tất định.
  Người implement tìm đúng phần tử bọc ở đoạn dựng thẻ media (quanh chỗ `style_attr`), kiểm bằng
  `hf_style_demo.py stills|determinism|regress`; composition không có media `tone` phải ra HTML y như cũ.
- Kiểm trùng byte `seen_assets` (sha1 trên file cuối) vẫn đúng vì tone tất định.

### 4.5 Đen trắng tư liệu: sepia lẻ hay khối ký ức

**Bước A, đạo diễn chọn theo lời (`shotlist.rebalance(..., look: dict | None = None)`, hàm thuần; `look=None` → đầu ra y
như hôm nay):**

1. Beat có `re.search(RC.MEMORY_CUES, fold(lời))`, bắt đầu sau `OPENING_S`, vai thuộc `MEMORY_ROLES`, và bảng
   `community_first` / `FALLBACK` của vai có `("public", …)` → **hạt giống**.
2. Mở rộng về sau tối đa `MEMORY_BLOCK_MAX − 1` beat liền kề cùng chương, vai thuộc `MEMORY_ROLES`, chưa có media được
   bảo vệ (clip, `lock`, Pexels đã đóng băng). Gặp DATA / KEY / QUOTE / CHAPTER / REACT / CALLBACK / CHAR thì dừng.
3. Nhóm < `MEMORY_BLOCK_MIN` beat → bỏ. Số nhóm ≤ `max(1, tổng giây // MEMORY_SECONDS_PER_BLOCK)`; hai nhóm cách nhau
   ≥ `MEMORY_MIN_GAP_S`; ưu tiên hạt giống xuất hiện sớm hơn. Mọi beat trong nhóm vẫn phải vừa trần `public` /
   `pdvideo` (`_Ctx.share_ok`); không vừa thì cắt đuôi nhóm.
4. Beat trong nhóm: `source = "public"`, `via = "pdvideo"` nếu `hold_s ≤ PDVIDEO_CURATED_MAX_S` và còn trần pdvideo,
   không thì `"image"`; thêm `b["memory"] = id`, `source_plan` giữ như luật cân lại. Ghi `sl["look"]["memory"]`.
   Nhóm 3 beat cùng nguồn `public` vừa đúng `SOURCE_RUN_MAX`.

**Bước B, `fill` xác nhận (`Realiser`):**

- Beat có `b["memory"]`: `realise(b, only=("public",))` với `ctx["archival"] = True`: `_catalog` và `_public_still` xếp
  ứng viên có `year < 1960` (catalog) hoặc truy vấn tư liệu (`PUBLIC_QUERIES[profile]["ESTAB"]`, `PDVIDEO_QUERIES`) lên
  trước; pdvideo được `fetch` ngay để đo.
- Sau khi gắn hết: `assign_tone_modes(row, sl)`:
  1. `mono(spec)` = `hf_tone.measure(file)["mono"]` và `kind` thuộc `LOOK_ARCHIVAL_KINDS`. Ảnh AI, stock không bao giờ
     tính là tư liệu đen trắng.
  2. Trong mỗi nhóm `memory`: lấy dãy liền nhau dài nhất các shot `mono`. Dài ≥ 2 → các shot đó nhận
     `tone_mode: "memory"` + `memory: {id, pos, n}`. Còn lại trong nhóm: mono → `sepia`, có màu → `std`.
  3. Ngoài nhóm: mọi shot mono → `sepia`. Riêng trường hợp tình cờ có 2–3 shot mono tư liệu liền nhau (cùng chương) mà
     chưa vượt số khối cho phép → cũng thành khối `memory` (đạo diễn không chọn nhưng kết quả đúng luật).
  4. Dãy mono dài hơn 3: 3 shot đầu là khối, phần dư xét lại từ đầu (dư 1 → `sepia`).
  5. Shot đầu khối, nếu là `pdvideo` chưa có `label`: thêm `label` `"TƯ LIỆU"` (catalog có `year` → `"TƯ LIỆU <năm>"`).
     Nhãn trên khung là tính năng sẵn có của pdvideo; đây không phải credit.
- Nhóm không đủ 2 shot mono: `sl["look"]["memory"]` của nhóm ghi `"failed": true`; beat vẫn giữ media đã gắn.

**Mở đầu 0–40 s (khi có look, thêm vào luật O1/O3 sẵn có):**

- Không khối ký ức, không `sepia`: ứng viên đo ra mono bị loại trong 0–40 s.
- pdvideo trong 0–40 s phải có `source_h ≥ OPENING_ARCHIVAL_MIN_H` (bản 640×480 không mở bài).
- Vibe: dải `warn` thành `reject` (`opening_strict`), kể cả ở catalog tuyển tay thì chỉ cảnh báo đậm (`!!`).
- Mọi media trong 0–40 s phải có `tone` (cổng `look_chua_tone` mức block, mục 6.3); `tone: false` không được dùng ở đây.
- `COMMUNITY_OPENING`, cấm reuse/HF, câu 1 không lấy video ngoài: giữ nguyên.

## 5. Tương tác

### 5.1 Tương thích ngược

- Không `sl["look"]` → `fill`, `rebalance`, `prepare`, bridge, cổng: không nhánh mới nào chạy. `tests/fixtures/
  media_plan_fill_backcompat.json` và golden rebalance không đổi.
- Plan đã fill trước PR, chưa render, muốn dùng look: `media_plan.py look <pid> --on --write` rồi `fill --write`.
- Plan đã render/đăng: không đụng. Render lại ra đúng như cũ vì spec không có `tone`.
- `profiles.json` chỉ thêm id mới (`fs.2`); id đã phát hành không sửa số. Đổi thuật toán thì tăng `algo` và giữ nhánh
  `algo` cũ trong `hf_tone` chừng nào còn plan chưa đăng dùng nó.

### 5.2 Bằng chứng và ghi công (`hf_evidence.py`)

- `hf_tone.with_edit`: `ev["edits"] += ["tone:<id>:<mode>"]`, `ev["modifications"] += ["color"]` (thêm `"grain"` luôn đi
  kèm, `"soften"` khi có), `ev["file"]["toned"] = {"local", "local_sha256", "tone", "mode", "shift", "scale"}`.
- `_MOD_VI |= {"color": "chỉnh màu", "grain": "thêm hạt phim", "soften": "làm mềm"}`.
- `description_lines`: BY-SA đã sẵn câu "đã …; phần đã chỉnh phát hành theo <giấy phép>" → tự có "đã chỉnh màu, thêm hạt
  phim". BY: câu sẵn có "đã chỉnh sửa" (hoặc "đã phóng to, chỉnh sửa" của nhánh dpla) đã đủ, không sửa. PD / CC0 / giấy
  phép nền tảng: không thêm dòng.
- Credit không có `evidence` (ảnh AI, cache cũ): `with_edit` trả nguyên.

### 5.3 dHash, sha256, sổ cái

Tất cả tính trên file gốc: `_still_ok`, `dhash_clear`, `similar_pairs`, `stock_sha256`, `<clip>.src.json`,
`visual_ledger`. File dẫn xuất nằm ngoài `ai_media/` nên `have_names` không thấy.

### 5.4 Dọn dẹp

`hf_cleanup`: thêm `chunks_cache/tone` và `chunks_cache/vibe` (45 ngày không dùng). `chunks_cache/models/` không dọn.

## 6. Hiệu chỉnh và QA

### 6.1 `tools/long/look_calibrate.py`

```
look_calibrate.py collect fs [--episodes 8]    # gom asset thật của các tập FS đã render gần nhất → library/look/calib_fs.jsonl
look_calibrate.py sheet fs [out.jpg]           # tờ ảnh đánh số các dòng chưa có nhãn (384×216, 5 cột, như hf_media_sheet)
look_calibrate.py label fs 12,13,40=bad 77=culture:th 5-9=good
look_calibrate.py dist fs [--vibe fs.1]        # in phân bố điểm + ngưỡng đề xuất
look_calibrate.py tone-ref fs [--episodes 6]   # in mean/std LAB trung vị của ảnh AI kênh (để chép vào profiles.json)
```

- `collect`: đọc `out/<id>.render.json` (media thật đã dùng), `.stock.json`, ảnh `ai_media/<key>/ai_b*.png` của các tập
  đã qua `qa_gate --approve` (sổ cái hình). Mặc định gán `good` cho asset của tập đã đăng; id trong
  `library/media_blocklist.json` còn file trong cache gán `bad`. Mỗi dòng: `{"sha256", "path", "source", "role",
  "episode", "label", "text_en"}`. File jsonl nằm trong git (chỉ sha + nhãn + đường dẫn tương đối, không ảnh).
- Mục tiêu bộ nhãn trước khi enforce: mỗi kênh ≥ 150 `good`, ≥ 40 `bad` (Lead gắn tay từ tờ ảnh: lấy 100 ứng viên bị
  loại/lướt qua của một lượt `fill --online` thật), ≥ 15 dòng `culture:*`.
- `dist` in: theo nhóm nguồn và theo nhãn, các mức p2 / p5 / p25 / p50 / p75 / p95 của `s`; bảng ngưỡng: với mỗi ngưỡng
  ứng viên, % `bad` bị loại và % `good` bị loại oan. Đề xuất: `reject_below` = ngưỡng cao nhất loại oan ≤ 2 % `good`;
  `warn_below` = p15 của `good`. Nếu ở ngưỡng đó loại được < 30 % `bad` → in "vibe không tách được, giữ shadow".
  Với culture: ma trận nhầm lẫn trên các dòng `culture:*` + `good` có lời khớp `when`.
- Enforce = người sửa `profiles.json`: thêm `vibe` id mới (`fs.2`) với ngưỡng đã đo, `"mode": "enforce"`, `"calibrated":
  {"date", "n_good", "n_bad", "fp_good"}`, rồi đổi `LOOK_DEFAULT`. CLI không tự ghi cấu hình.

### 6.2 `tools/long/look_sheet.py` (tờ trước/sau cho Lead/PO)

```
look_sheet.py L_fs_xxx [out.jpg] [--tone fs.1] [--chapter 2] [--only community|ai|stock|archival]
```

- Mỗi media của plan theo thứ tự câu: ô trái = gốc, ô phải = sau tone (dùng `hf_tone.ensure`; plan chưa bật look thì
  dùng `--tone` để xem thử, không ghi gì vào plan). Clip lấy khung giữa. Nhãn ô: số câu, nguồn, vai, `tone_mode`, điểm
  vibe nếu có, viền cam cho `warn`, khung tím nối các shot của một khối ký ức.
- Hai dải tóm tắt ở cuối: "dải phim" gốc và "dải phim" sau (mỗi shot một ô 96×54 liền nhau theo thời gian) để nhìn một
  phát thấy tông cả tập có đều không.
- In ra terminal: độ lệch giữa các asset (std của mean L / a / b) trước và sau; 10 asset lệch tham chiếu nhiều nhất sau
  tone. Không cần torch.
- Thêm một dòng vào skill `long-video` (bước xem trước ảnh): chạy `look_sheet` trước render khi plan có look.

### 6.3 Cổng (`visual_gates.gates`, chỉ khi `sl.get("look")`; đọc plan + sidecar cache, không mạng, không mô hình)

| Mã | Mức | Điều kiện |
|---|---|---|
| `look_chua_tone` | block | `sl.look.tone` có mà media đủ điều kiện (4.2) thiếu `tone` (tập nửa chỉnh nửa không). `tone: false` ngoài 0–40 s: warn. |
| `look_memory_le` | block | Shot `tone_mode: memory` không nằm trong dãy 2–3 shot memory liền nhau cùng `memory.id`; hoặc memory/sepia trong 0–40 s. |
| `look_memory_nhieu` | warn | Số khối > `max(1, tổng giây // 600)` hoặc hai khối cách nhau < 180 s. |
| `look_vibe` | warn | Media có `vibe.v == "warn"` (liệt kê câu, điểm, lý do văn hoá nếu có). |
| `look_lech_tong` | warn | Sidecar tone có `stats_after` lệch tham chiếu: `|ΔL| > 22` hoặc `hypot(Δa, Δb) > 14`. Thiếu sidecar → bỏ qua. |
| `look_gentle` | block | BUD: media bảo tàng vai CHAR/INSERT/SYMBOL có `tone` mà `tone_mode` không phải `gentle` / `sepia`. |

Mức block chỉ chặn ở `qa_gate` như các cổng hình khác; `fill --write` chạy lại là tự sửa được ba cổng block.

## 7. Test (đều offline; `tests/`; chỉ numpy + Pillow + stdlib; không torch, không ffmpeg, không mạng)

`tests/conftest.py`: fixture autouse `_no_real_look` (cùng kiểu `_no_real_upscaler`): `hf_vibe.MODEL_DIR` → thư mục tạm
rỗng, `hf_vibe.weights_dir = lambda download=True: None`, `hf_vibe._STATE = {}`, `hf_tone.CACHE` → `tmp_path`,
`hf_tone.RUN_FFMPEG` → hàm giả ghi file đích. Bọc `try: import … except ImportError: return`.

Scorer giả (`tests/look_fakes.py`): `embed_images` trả vector 8 chiều tính từ màu trung bình ảnh; `embed_texts` trả vector
theo bảng từ khoá (`"warm"`, `"neon"`, `"thai"`, `"vietnamese"`…). Ảnh thử 48×27 một màu.

`tests/test_hf_tone.py`
1. `rgb_to_lab` / `lab_to_rgb` khứ hồi trên 4096 màu: sai ≤ 1/255.
2. Ảnh đã đúng tham chiếu → `shift ≈ 0`, `scale ≈ 1`; kết quả lệch gốc ≤ 3 × sigma hạt.
3. Ảnh xanh lạnh sáng: sau `std`, mean a/b tiến đúng 50 % về tham chiếu (± 0,5) khi chưa chạm kẹp; ảnh lệch xa: chạm
   kẹp ±6.
4. Tất định: hai lần `ensure` (xoá cache giữa chừng) cho cùng sha256.
5. Ảnh xám → `mono` True; `sepia` cho b > 0 ở vùng trung tính, điểm đen và trắng lệch < 2; `memory` cho chroma nhỏ hơn
   sepia.
6. `gentle` trên ảnh vàng đồng: bất biến ở 4.3.
7. Clip: `RUN_FFMPEG` giả nhận lệnh có `lut3d=`, `all_seed=`; file `.cube` có 33³ dòng dữ liệu; dòng của màu (0,5; 0,5;
   0,5) khớp `apply_array` trong 1/255.
8. `ensure` với file hỏng / thiếu numpy (monkeypatch import) → None, không ném.
9. `with_edit`: evidence BY-SA → `description_lines` có "đã chỉnh màu"; Credit không evidence → y nguyên; chồng với
   `upscale_2x_realesrgan` → cả hai có mặt, đúng thứ tự.

`tests/test_hf_vibe.py`
10. Không trọng số → `available()` False, `verdict` trả `skip`.
11. Scorer giả: margin đúng dấu; `reject` / `warn` / `pass` theo ngưỡng; `shadow` hạ reject → warn; `opening` nâng warn →
    reject.
12. Cache: gọi hai lần, scorer giả chỉ được gọi một lần; khoá theo nội dung (đổi tên file vẫn trúng cache).
13. Culture: lời không khớp `when` → không xét; ảnh không qua `gate` → không xét; nhãn `hard` thắng xa → reject; nhãn
    `soft` thắng xa → warn; sát nút → pass/warn đúng dải.
14. `weights_dir`: file sai sha256 (file tạm 10 byte) → đổi tên `.bad`, None (urlopen bị monkeypatch).

`tests/test_media_plan_look.py`
15. Không `sl.look` → `fill` ra đúng golden backcompat hiện có (chạy lại test cũ, không sửa fixture) và
    `M.VIBE` không được gọi.
16. Có look, `M.VIBE` giả loại ứng viên 1 → `_public_still` nhận ứng viên 2; `hashes` không chứa dHash ứng viên 1;
    `rejected` có ref 1.
17. Mọi ứng viên bị loại → beat `community_miss` về AI (như #617), `fill` không ném.
18. Catalog tuyển tay bị chấm `reject` → vẫn được gắn, spec có `vibe.v == "warn"`.
19. `stamp_tone`: local/museum/pdvideo/pexels có `tone`; `asset`, spec có `treatment`, `tone: false` không có; chạy hai
    lần plan không đổi.
20. `assign_tone_modes`: (a) 3 mono tư liệu liền nhau trong nhóm → 3 × memory, pos 0..2; (b) 1 mono lẻ → sepia; (c) 4
    liền → 3 memory + 1 sepia; (d) mono trong 0–40 s → không được gắn (ứng viên bị loại); (e) ảnh AI xám → `std`;
    (f) BUD CHAR bảo tàng → gentle, không bao giờ memory.

`tests/test_shotlist_memory.py`
21. `rebalance(look=None)` == đầu ra hiện tại (golden sẵn có).
22. Lời có "ngày xưa" ở beat PLACE + 2 beat BREATH/ESTAB sau → một nhóm 3 beat `public`; có beat DATA chen → nhóm 2;
    hạt giống trong 0–40 s → không nhóm; tập 12 phút có 3 hạt giống → chỉ 1 nhóm; trần `public` đầy → không nhóm.

`tests/test_bridge_look.py`
23. `resolve_media` spec stock không `tone` → grade == `HOUSE_GRADE[domain]`; có `tone` → `""`; có `tone` + `treatment`
    → treatment.
24. Spec museum có `tone` (fetch giả) → file trong assets là bản dẫn xuất; evidence có `edits`; thứ tự gọi upscale →
    tone (hai hook giả ghi thứ tự).
25. HTML của composition không có media `tone` giống hệt trước PR (so chuỗi với bản dựng trên cùng fixture); có `tone`
    → có đúng một `data-look-vig` trên media layout `full`, không có trên `pinned`.

`tests/test_visual_gates_look.py`: 26. Mỗi mã ở 6.3 một ca đạt, một ca vi phạm; không `sl.look` → không mã `look_*` nào.

`tests/test_pexels_long_look.py`: 27. `prepare(look=None)` y như cũ; có look: `VIBE` giả loại clip đầu → lấy clip kế;
`hf_tone.ensure` được gọi cho mỗi file đóng băng; `stock_sha256` vẫn là sha của file GỐC.

`tests/test_look_tools.py`: 28. `look_sheet` trên plan tạm 4 media → file JPEG đúng cỡ, không cần torch.
29. `look_calibrate dist` với jsonl giả + scorer giả → in đúng p50 và ngưỡng đề xuất.

Chạy cả test ở gốc repo trước PR (`test_*.py`), theo luật 17/11.

## 8. Không đổi

- `HOUSE_GRADE`, `CINE_GRADES`, `FORBIDDEN_TREATMENT`: giữ nguyên giá trị. Short, CL, studio: không đụng.
- `shotlist.build`, bảng `FALLBACK` / `COMMUNITY_FIRST`, trần `_CAPS`: không sửa.
- `hf_upscale.py` và các khoá `PUBLIC_UPSCALE*`: không sửa; chỉ gọi tone sau nó.
- Không thêm gói vào `pyproject.toml` / `.venv`. Không thêm bước nào chạy mỗi khung hình lúc render.
- Thumbnail (`hf_long_thumbnail`, `thumb_cb`), `chapter_bg`, cảnh HF/sơ đồ/chữ: không qua look.
- `library/media_blocklist.json`: không ghi (máy Lead đang có sửa chưa commit).
- Không tự bật: `LOOK_NEW_SHOTLISTS = False`, vibe `mode: "shadow"`.

## 9. Rollout: 2 PR

**PR 1 — tone (không mô hình):** `hf_tone.py`, `library/look/profiles.json` (phần `tone`), khoá `RC.LOOK_*` phần tone,
`sl["look"]` + schema + lệnh `media_plan.py look`, `stamp_tone`, `assign_tone_modes` (sepia + khối ký ức "tình cờ", luật
0–40 s cho mono), `bridge._toned_media` + grade + vignette CSS, `prepare` gọi `ensure`, evidence, `hf_cleanup`,
`look_sheet.py`, `look_calibrate.py tone-ref`, cổng `look_chua_tone` / `look_memory_le` / `look_lech_tong` /
`look_gentle`, test 1–9, 15, 19–20, 23–26, 28. Nghiệm thu: một tập FS và một tập BUD đang chờ render bật bằng
`look --on`, Lead gửi PO tờ `look_sheet`; render một chương, `hf_qa` + `qa_sheet` không lỗi mới.

**PR 2 — vibe + đạo diễn ký ức:** `hf_vibe.py`, phần `vibe` / `culture` của profiles, hook `M.VIBE` / `pexels_long.VIBE`,
`_vibe_gate`, pdvideo fetch lúc fill, `gentle` theo CLIP, `rebalance(look=)` nhóm ký ức theo lời + `ctx["archival"]`,
`look_calibrate.py collect|sheet|label|dist`, cổng `look_vibe` / `look_memory_nhieu`, test 10–14, 16–18, 21–22, 27, 29.
Ra mắt ở `shadow`. Sau 3 tập mỗi kênh có log điểm + bộ nhãn đạt mục 6.1: Lead chạy `dist`, thêm id `*.2` chế độ enforce
(sửa cấu hình, không cần PR code).

Cả hai PR cắt nhánh sau khi `feat/dpla-upscale` vào main. Ticket ghi rõ worktree (luật 11/11).

## 10. Câu hỏi cho PO (kèm đề xuất)

1. **Vignette đặt ở đâu?** PO duyệt "tính sẵn lúc nạp, không tính lúc render". Màu, hạt, làm mềm làm đúng như vậy.
   Riêng vignette nướng vào ảnh tĩnh sẽ lệch tâm ở mọi shot reuse cắt khung, pano lia và ảnh ghim. **Đề xuất:** vignette
   là một lớp CSS tĩnh trên khung media (không tính toán theo khung hình, chỉ áp cho media đã tone). Nếu PO muốn tuyệt
   đối không có gì ở render: bỏ vignette cho ảnh tĩnh, chỉ nướng vào clip.
2. **Tham chiếu tông = ảnh AI của chính kênh?** Số đo: AI FS tối và ấm (L 27), nguồn cộng đồng sáng hơn 10–24 điểm.
   **Đề xuất:** dùng trung vị ảnh AI làm tham chiếu, kéo màu 50 % nhưng độ sáng chỉ 30 % và kẹp ±6 L, để ảnh bảo tàng
   nền sáng không bị xám đục. PO xem tờ `look_sheet` của tập mẫu rồi mới bật mặc định.
3. **Khi nào lọc vibe được quyền loại ảnh, và phạm vi văn hoá?** **Đề xuất:** 3 tập đầu mỗi kênh chạy `shadow` (chỉ cảnh
   báo), Lead gắn nhãn khoảng 200 ảnh/kênh, đạt "loại oan ≤ 2 % ảnh tốt" mới enforce. Kiểm lệch văn hoá chỉ cho FS, chỉ
   loại khi rõ Thái / Nhật / Ấn / Khmer / phương Tây; nghi Trung Hoa chỉ cảnh báo. BUD không kiểm văn hoá (Phật giáo đa
   xứ), nhưng ảnh tượng Phật luôn đi chế độ `gentle`. Khối ký ức: tối đa 1 khối / 10 phút, không ở 0–40 s.

## 11. Rủi ro còn lại

- CLIP B/32 yếu ở phân biệt văn hoá tinh (đo 0.2). Thiết kế chỉ loại ở trường hợp rõ; hiệu chỉnh có thể kết luận "giữ
  shadow vĩnh viễn" cho culture. Khi đó thử mô hình khác (SigLIP, bản LAION) chỉ là đổi `MODEL` + id vibe mới; chưa đo.
- Hạt tĩnh trên ảnh và hạt động trên clip không giống hệt nhau. Ở sigma 2,5 khó thấy; nếu PO thấy lệch thì hạ
  `clip_sigma` hoặc tắt hạt ảnh tĩnh bằng profile mới.
- Clip stock mã hoá hai lần (cắt 0,8× rồi tone, CRF 18). Chấp nhận; muốn gộp một lần thì phải đổi `stock_sha256` (phá
  tương thích), không làm.
- Tone lần đầu của một tập tốn 3–8 phút (ảnh 0,4 s, clip 3–6 s); nằm ở `fill` / `prepare`, không ở render.
- Bẫy MPS phụ thuộc phiên bản torch/transformers; tự kiểm khớp CPU là chốt chặn, không được bỏ khi nâng phiên bản.
