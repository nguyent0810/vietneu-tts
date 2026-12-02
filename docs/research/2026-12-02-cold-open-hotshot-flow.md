# Cold open và hot shot bằng clip Flow (Omni 1.2) cho 5 kênh

Ngày 02/12/2026. Nguồn nội bộ ghi đường dẫn; nguồn ngoài ghi link; không biết thì ghi UNKNOWN.

## 1. Tóm tắt

1. Long FS 30' mất 75–92% người xem trong 90 giây đầu; thứ giữ người xem là cảnh cụ thể trong 15–20 giây đầu, không phải lộ trình hay chữ (`.claude/skills/long-script/references/evidence.md`).
2. Luật PO: 40 giây đầu phải có hình động thật (clip, pan, parallax có chất nghệ thuật); push_in/zoom không tính; mỗi Long 4–6 clip tại mở đầu, ~50%, ~75% (memory `feedback_flow_video_omni12`, `feedback_long_opening_visual`).
3. Công thức clip: khung đầu AI (Grok/ChatGPT) + một chuyển động máy thật + một chuyển động môi trường + ánh sáng + "no text". Flow chỉ dùng cho video, không chạy lô ảnh (`feedback_image_source_failover`).
4. Giá thật trong sổ cái: 6 s = 18 credit (3/s); 64/75 lượt là 6 s. Một Long 5 clip x 6–8 s = 90–120 credit; hết credit thì làm clip mở đầu trước.
5. Mỗi kênh có vùng cấm riêng (FS không hình doạ, BUD không đồ hiện đại và chữ không che Phật, CL không máu me, CK không hứa lãi).

## 2. Nguyên tắc chung

**Bằng chứng nội bộ**
- B5 giây 0–18 chỉ mất 4 điểm vì mở bằng cảnh cụ thể; mất 25 điểm ở giây 18–37 khi đóng vòng sớm và nói meta (evidence.md).
- Mọi câu "video này sẽ..." làm rơi 17–52 điểm (`docs/prompts/long-v3/nghien_cuu.md` §2). Clip mở đầu phải đi cùng câu nghịch lý, không đi cùng câu giới thiệu.
- Điểm thưởng ở 50% và cảnh mạnh ở 75% đã nằm trong khuôn long-script, nên hot shot đặt đúng hai mốc đó.

**Bằng chứng ngoài** (nguồn blog là kinh nghiệm, không phải đo lường)
- YouTube Help: báo cáo giữ chân có chỉ số intro ở mốc 30 giây; video vào danh sách "intro trên mức thường" khi từ 50% trở lên còn xem sau 30 giây. [YouTube Help, Content tab analytics tips](https://support.google.com/youtube/answer/12942217?hl=en). Báo cáo cũng khuyên đưa nội dung "top moments" lên sớm hơn: [Measure key moments](https://support.google.com/youtube/answer/9314415?hl=en).
- vidIQ: intro nên ≤ 10 giây, mở bằng hành động hoặc kết quả liên quan thay cho lời chào, và phải khớp title/thumbnail. [vidIQ](https://vidiq.com/blog/post/youtube-intros/). Ngưỡng 70%/80% ở mốc 30 giây của 1of10 không có nguồn chính thức: [1of10](https://1of10.com/blog/how-to-hook-viewers-in-the-first-30-seconds-of-a-youtube-video).
- Blog YouTube: người xem phải biết video về gì trong 5 giây đầu. [YouTube Blog](https://blog.youtube/creator-and-artist-stories/four-tips-to-hook-your-viewers-on/).
- Google (Veo 3.1): chuyển động máy quay (dolly, tracking, crane, aerial, slow pan, POV) là đòn bẩy mạnh nhất cho cảm xúc; mô tả cả âm thanh mong muốn. [Cloud blog](https://cloud.google.com/blog/products/ai-machine-learning/ultimate-prompting-guide-for-veo-3-1).
- Google (Vertex): với image-to-video, viết rõ chuyển động máy, chuyển động chủ thể và thay đổi môi trường; gọi người trong ảnh bằng "the woman", "he", "they". [Best practices](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/video/best-practice).
- Google Flow: nêu rõ chủ thể, hành động, môi trường, ánh sáng, phong cách; prompt không được mâu thuẫn với ảnh. [Flow help](https://support.google.com/flow/answer/16353334?hl=en). Ảnh đưa vào sẽ là khung đầu của clip. [Gemini photo-to-video](https://blog.google/products/gemini/gemini-photo-to-video-tips/).
- Veo 3.1 / Omni 1.2: giới hạn độ dài, chất lượng với chữ trong ảnh: UNKNOWN (chưa thấy trang chính thức nêu Omni 1.2).

**Quy tắc làm clip**
| Mục | Quy tắc | Gốc |
|---|---|---|
| Khung đầu | Ảnh AI đã soát, không chữ, chủ thể rõ ngay frame 1 | memory flow_omni12 |
| Chuyển động "thật" | Máy dolly/track/crane/orbit có thị sai (vật gần trượt nhanh hơn vật xa), kèm chuyển động môi trường (khói, vải, mưa, bụi). Không dùng "zoom in" đơn thuần | PO 21/11 |
| Độ dài | Cold open 6–8 s (đủ cho 1–2 câu nghịch lý); hot shot giữa bài 5–6 s; Short 4–5 s, chỉ 1–3 s đầu là hot shot | sổ cái: 6 s phổ biến nhất |
| Đồng bộ lời | Câu nghịch lý đọc trùng lúc chuyển động rõ nhất (giây 1–4); chuyển cảnh cắt ở cuối câu; clip không có tiếng (dùng nhạc/SFX của kênh) | UNKNOWN cho việc tắt âm của Omni |
| Vị trí | Dòng 1 của kịch bản dùng clip; không chữ khoá, không thẻ chữ trong 10 giây đầu (lint mo_* PR #418) | feedback_long_opening_visual |
| Chữ | Không chữ trong ảnh và clip; không credit lên video | feedback_no_onscreen_credits |

## 3. Công thức theo kênh

Giọng kênh: FS thầy phong thuỷ, huyền bí, không hù doạ, không hứa tiền; BUD ấm, chữa lành, kể truyện thời Đức Phật. Với kênh `creator_v2`: CL "Into The Killer's Mind" (tội phạm, Long chuẩn yakuza/mafia/ripper...; `creator_v2/CLAUDE.md`); MIM "Mind in the Machine" (lịch sử/công nghệ, Apollo, dịch máy; `creator_v2/docs/channels/mind-in-the-machine/`); CK "Biểu Đồ Biết Nói" (tài chính cá nhân, "tiền bạc giải thích bằng dữ liệu", không mẹo đầu tư; `creator_v2/docs/channels/chung-khoan/2026-10-06-positioning.md`). Giọng cụ thể của CL, MIM ngoài mô tả này: UNKNOWN, Lead kiểm lại.

### FS (phong thuỷ, tử vi)
Cấm: xác chết, cảnh ma, điềm xấu, người khóc đau khổ, tiền bay/vàng chất; không cảnh hứa phát tài.

| # | Chủ thể và khung đầu | Prompt chuyển động (EN) | Dài | Vị trí |
|---|---|---|---|---|
| F-a | Bàn la bàn đồng và bát quái cổ trên bàn gỗ, khói hương bay lên (ảnh: "close-up of brass luopan compass on dark wood, incense smoke, warm lantern light") | Slow dolly forward and slightly rightward past the compass, the needle trembles then settles, incense smoke curls and drifts across frame, shallow depth of field, warm flicker, no text | 6–8 s | 0–8 s |
| F-b | Căn nhà cổ lúc chạng vạng, cửa sổ sáng (nghịch lý "cùng tuổi, hai kết cục") | Slow crane up from the doorway to reveal the courtyard and roof, paper lanterns sway, mist moves low over the ground, dusk blue to warm amber, no text | 6 s | 0–8 s hoặc 50% |
| F-c | Thầy trong áo dài tối, tay đặt quân cờ/đồng xu lên bàn Kinh Dịch | He lifts one hand and places a coin on the table, camera orbits slowly around, incense smoke passes between lens and subject, soft rim light, no text | 6 s | ~75% |
| F-Short | Vòng bát quái phát sáng quay chậm giữa khói | Camera pushes through drifting smoke toward a glowing bagua ring that begins to turn, gold light pulses once, no text | 4–5 s | giây 0–3 |

### BUD (Phật giáo)
Cấm: đồ hiện đại (điện thoại, xe, nhựa, đèn điện); chữ hoặc phụ đề che Đức Phật (AI được vẽ Phật, `feedback_bud_buddha_images`); chuyển động gấp, cắt nhanh. Chuyển động chậm, như thở. Bối cảnh Ấn Độ cổ: rừng, sông, áo vải, đèn dầu.

| # | Chủ thể và khung đầu | Prompt chuyển động (EN) | Dài | Vị trí |
|---|---|---|---|---|
| B-a | Người mẹ bước qua làng đất, bế con đã mất (truyện hạt cải), ánh chiều | Very slow tracking shot following her from the side, dust rises with each step, cloth edge moves in wind, warm late-afternoon light, ancient India, no text | 8 s | 0–8 s |
| B-b | Thái tử ngồi dưới cây bồ đề ven sông, bình minh | Slow crane down through leaves to the seated figure, mist drifts over the river, light rays shift gently, he stays still and calm, no text | 8 s | 0–8 s hoặc 50% |
| B-c | Đức Phật ngồi giữa rừng, ánh sáng xuyên lá | Gentle orbit a quarter turn around the seated Buddha, leaves flutter, dust motes float in sunbeams, soft golden light, figure remains still, no text | 6–8 s | ~75% |
| B-Short | Giọt nước rơi trên lá sen, mặt hồ lan sóng | Macro shot, one drop falls on a lotus leaf and rolls, ripples spread on the pond behind, slow pull back, soft dawn light, no text | 4–5 s | giây 0–3 |

### CL (tội phạm, lịch sử đen)
Cấm: máu me, thi thể, cảnh hành hung; dùng bóng, đồ vật, ánh đèn gợi ý. Ảnh phỏng tác nhân vật rõ mặt được phép từ 17/11 (`creator_v2/CLAUDE.md`), nên gắn nhãn AI ở mô tả.

| # | Chủ thể | Prompt (EN) | Dài | Vị trí |
|---|---|---|---|---|
| C-a | Hẻm đêm Tokyo/Hồng Kông thập niên 80, đèn neon ướt mưa | Slow tracking shot down a rain-slick alley, neon reflections ripple in puddles, steam rises from a grate, a distant figure walks away, no text | 6–8 s | 0–8 s |
| C-b | Bàn thẩm vấn, đèn treo, hồ sơ giấy | Slow dolly in across the table toward a single case file, the overhead lamp sways slightly, cigarette smoke drifts, cold light, no text | 6 s | ~50% |
| C-c | Tàu/cảng đêm, thùng hàng | Aerial drift over a night harbor, container lights flicker, fog rolls across the water, no text | 6 s | ~75% |

### MIM (lịch sử, công nghệ)
Cấm: cắt rời sự kiện thật thành thoại bịa như lời thật (thoại phỏng dựng phải có nhãn, `creator_v2/CLAUDE.md`).

| # | Chủ thể | Prompt (EN) | Dài | Vị trí |
|---|---|---|---|---|
| M-a | Phòng điều khiển Apollo 1969, bảng đèn nhấp nháy | Slow dolly past rows of consoles, indicator lights blink, a paper strip feeds from a teletype, cigarette haze in the air, 1960s film look, no text | 6–8 s | 0–8 s |
| M-b | Tên lửa trên bệ phóng lúc rạng sáng | Slow crane up the rocket, vapor vents drift sideways in the wind, sunrise light creeps along the hull, no text | 6 s | ~50% |
| M-c | Bàn làm việc người dịch/lập trình viên thập niên 50–60, thẻ đục lỗ | Camera glides along a desk of punched cards and typewriter keys, a hand slides a card into a reader, warm desk lamp, dust motes, no text | 6 s | ~75% |

### CK (tài chính cá nhân)
Cấm: tiền bay, hình hứa giàu nhanh, nhân vật AI xưng chuyên gia (positioning §1.4). Dùng chuyển động vật thật: phố, sàn, ví tiền, bảng giá.

| # | Chủ thể | Prompt (EN) | Dài | Vị trí |
|---|---|---|---|---|
| K-a | Sáng sớm ở quán cà phê, người trả tiền, ví trong tay | Slow dolly in on a hand counting coins and notes beside a cup, steam rises, morning light shifts across the table, no text | 6 s | 0–8 s |
| K-b | Phố Sài Gòn lúc tan tầm, xe cộ chuyển động | Slow tracking shot along a busy evening street, motion-blurred traffic lights, shop signs blurred and unreadable, no text | 6 s | ~50% |
| K-c | Bảng giá cổ phiếu cũ trên tường (không chữ đọc được) | Camera tilts up along a wall of glowing quote boards, digits flicker, dust in the projector beam, no readable text | 6 s | ~75% |

## 4. Công thức prompt image-to-video

`[Camera move + tốc độ] + [chủ thể làm gì, gọi bằng "he/she/they"] + [chuyển động môi trường] + [ánh sáng, giờ] + [giữ nguyên khung đầu] + "no text"`

**5 ví dụ tốt**
1. Slow dolly forward past a brass compass, the needle trembles and settles, incense smoke curls across frame, warm flicker, no text.
2. Slow tracking shot following her from the side, dust rises with each step, cloth moves in the wind, late-afternoon light, no text.
3. Slow crane up from the doorway to the roof, lanterns sway, low mist drifts, dusk blue to amber, no text.
4. Gentle quarter orbit around the seated figure, leaves flutter, dust motes in sunbeams, he stays still, no text.
5. Slow dolly in across the table, the lamp sways slightly, smoke drifts, cold light, no text.

**3 ví dụ xấu**
1. "Zoom in on the compass, cinematic, epic." Chỉ phóng to, không có chuyển động thật, "epic" vô nghĩa.
2. "The monk walks, talks, bows, then flies up into the sky and the temple burns." Quá nhiều hành động trong 6 s; làm biến dạng mặt và khung đầu.
3. "Show the title 'PHONG THỦY 2027' glowing above the house." Chữ bị vẽ sai; kênh cấm chữ trong clip.

Mẹo: một chuyển động máy cho mỗi clip; prompt không mâu thuẫn với ảnh (Flow help); tránh "fast", "shaky" khi vẽ khuôn mặt nhân vật Phật.

## 5. Ngân sách credit

Số đo thật (`output/cl_staging/long/research/flow_credit_ledger.jsonl`, 75 dòng): 6 s = 18 credit (64 lượt), 5 s = 15, 7 s = 21, 8 s = 24, 10 s = 30. Đúng 3 credit/giây. Hạn mức tháng: UNKNOWN (hạn mức Flow reset cuối tháng, memory `feedback_flow_credit_use`; Lead đọc số còn lại trong Flow).

| Kịch bản | Tính | Credit |
|---|---|---|
| 1 Long, 4 clip x 6 s | 4 x 18 | 72 |
| 1 Long, 5 clip (2 x 8 s + 3 x 6 s) | 48 + 54 | 102 |
| 1 Long, 6 clip x 8 s | 6 x 24 | 144 |
| Dự phòng tạo lại 30% | cộng thêm | +25–45 |
| 1 Short, 1 clip 5 s | 15 | 15 |

Tháng: 8 Long x ~100 = ~800 credit; thêm 20 Short ~300. Nếu hạn mức nhỏ hơn thì cắt theo thứ tự dưới.

**Ưu tiên khi hết credit**
1. Clip mở đầu 0–8 s của từng Long (retention giây 0–90 quyết định cả video).
2. Clip ~50% (điểm thưởng).
3. Clip ~75%.
4. Hot shot Short (giây 0–3), chỉ Short đã chọn làm kiểu thắng.
5. Phần còn lại dùng video công cộng/Pexels hoặc ảnh lia/parallax (PO cho phép thay, `feedback_flow_video_omni12`).
Mọi lượt: duyệt ảnh trước khi tốn credit; không chạy lô ảnh trên Flow; giãn 90–180 s giữa các clip và tối đa 20 clip/ngày; dừng ngay khi Flow báo "unusual activity" (`tools/long/flow_clips.sh`, memory 25–26/11).

Định dạng `clips.md`: mỗi mục `## clip_01`, một dòng ảnh `ai_xxx.png`, một dòng `Prompt: ...` (script `tools/long/flow_clips.sh` đọc bằng regex này).

## Cách dùng webauto flow (giao diện 12/2026)

Đo thật 02/12: clip 5 s ra 1280×720, Flow báo 15 credit trước khi bấm tạo, khớp sổ cái.

**Giao diện mới (02/12/2026):** Flow bỏ chat agent (23/11), quay về ô soạn có ô **Start / End** (khung đầu / khung cuối) và chip cài đặt "Video · 720p · 6s · x1" (`Settings trigger`). Popover gồm Image/Video, Frames/Ingredients, 16:9/9:16, model (Omni 1.2 Flash; Omni 1.1 và Veo 3.1 Fast/Quality báo "Leaving Dec 5"), 360p/720p, thanh **Length 3–15 s**, x1–x4 và dòng "Generating will use N credits". `webauto flow` tự nhận ra giao diện (`is_composer_ui`); giao diện agent cũ vẫn chạy như trước.

**Đăng nhập một lần** (hồ sơ `~/.webauto/profiles/flow`, giữ cookie; xem tài khoản bằng cách mở Flow có cửa sổ):
```bash
cd creator_v2 && .venv/bin/python -m webauto flow login
```

**Một clip mở đầu từ ảnh AI** (chạy ẩn được):
```bash
cd creator_v2 && .venv/bin/python -m webauto flow generate --mode video \
  --image ../output/cl_staging/long/research/ai_media/<key>/ai_001.png \
  --prompt "Slow cinematic dolly-in. Incense smoke drifts across the table ... No text." \
  --duration 6 --ratio 16:9 --out ../output/cl_staging/long/research/ai_media/<key>/ \
  --headless --purpose <long_id>
```
- `--duration` 3–15 (thanh Length), `--ratio 16:9|9:16` (Short dùng 9:16), `--res 360p|720p`, `--count 1–4`, `--model "Omni 1.2 Flash"` (mặc định; "Omni 1.2" cũng chọn được vì chỉ khớp một dòng).
- Code gắn khung đầu rồi **kiểm ô Start có ảnh**; không gắn được thì dừng, không để Flow tạo text-to-video.
- Mỗi clip ghi `output/cl_staging/long/research/flow_credit_ledger.jsonl` (model, giây, credit Flow báo, mục đích).

**Nhiều clip cho một Long:** viết `output/cl_staging/grokbot/<key>/clips.md` (mỗi mục `## clip_0N`, tên ảnh `ai_xxx.png`, dòng `Prompt: ...`) rồi `IDS="L_<key>" CLIP=clip_01 tools/long/flow_clips.sh` (giãn cách 90–180 s, trần 20 clip/ngày, dừng khi Flow báo bất thường). Hoặc `webauto flow shots` với file shots.

**Khi credit thấp** (banner "running low on Google Flow credits", reset hằng tháng): chỉ làm clip mở đầu (0–8 s) của Long sắp đăng gần nhất; mốc 50%/75% và Short dùng ảnh lia/parallax thay.

### Dự phòng khi Flow hết credit: Grok `image_to_video` (02/12/2026)
- `tools/long/grok_clip.py --image <khung đầu> --prompt "<chuyển động EN>" --out <clip.mp4> [--duration 6]`: Grok CLI dựng clip từ ảnh (~736×400, có tiếng), script bỏ tiếng và phóng cover 1920×1080. Đo thật: 6 s, chuyển động và khói giữ đúng khung đầu; độ nét kém Flow 720p một bậc, hợp cho cảnh nền/hot shot hơn cận mặt.
- `flow_clips.sh` mặc định `ENGINE=auto`: Flow trước; Flow lỗi thì thử Grok; Flow báo hết credit/giới hạn thì các clip còn lại chạy Grok. `ENGINE=grok` chạy thẳng Grok, `ENGINE=flow` chỉ Flow.
- Grok cần tắt Zero Data Retention: mở `grok` trong Terminal thật (TTY) → `/privacy` → Opt in. Bật ZDR thì script dừng (exit 3). Opt in nghĩa là xAI được lưu/dùng dữ liệu phiên Grok trên máy.
- Muse: `muse-cli send` chỉ gửi chữ (không đính ảnh khung đầu) và VM hay 502; chưa đưa vào luồng.

### Thứ tự nguồn clip (PO 02/12/2026): Gemini web → Flow → Grok
- **Gemini web** (`python -m webauto gemini-video generate --profile <hồ sơ> --image <khung đầu> --prompt "..." --out <clip.mp4> --headless`): chế độ Videos (Gemini Omni), đính ảnh làm khung đầu. Đo thật: 60–125 s/clip, 1280×720, 10 s; hậu kỳ cắt logo ✦ (bỏ 12,5% phải/dưới, giữ 16:9), bỏ tiếng, phóng 1920×1080. Tài khoản free không có "Create video".
- **Giới hạn:** gói Pro ~**5 clip/ngày/tài khoản** (đo 02/12). Hết lượt thì mục "Create video" mờ (`aria-disabled`) → exit 5. "Something went wrong" là lỗi lần đó (không tính lượt) → nguồn kế tiếp.
- **Hồ sơ theo kênh:** FS `~/creator_v2/gemini_profile` (cũng dùng viết lời), BUD `~/.webauto_profiles/gemini_bud`. Đăng nhập: `python -m webauto gemini-video login --profile <hồ sơ>`. Lần đầu mỗi tài khoản có hộp "Create videos with Gemini Omni" (Try it) và "Creating content from images and files" (Agree) — code tự bấm.
- `tools/long/flow_clips.sh` mặc định đi **Gemini → Flow → Grok**; `ENGINE=gemini|flow|grok` ép một nguồn.

### Ảnh Long bằng Gemini web (02/12/2026, khi Grok cạn)
- `cd creator_v2 && .venv/bin/python -m webauto gemini-video images --todo <todo_<key>.txt> --media-root ../output/cl_staging/long/research/ai_media --profile <hồ sơ kênh> --headless`
- Đọc đúng file todo của `media_plan.py todo` (`<key>/<name> | prompt`), bỏ ảnh đã có; mỗi ảnh một chat mới (ảnh thứ 2 cùng chat từng kẹt ở nút tải). Đo: ~25–40 s/ảnh, bản đầy đủ 2752×1536, cắt bỏ logo ✦ (giữ 93% từ góc trên trái, 16:9) → 1920×1080.
- Hết lượt ("Create image" khoá hoặc câu báo hết lượt) → dừng, exit 5. Thứ tự nguồn ảnh khi Grok cạn (PO 02/12, Lead tự điều phối): Gemini → ChatGPT (`webauto chatgpt images`) → Cloudflare FLUX (~50/ngày).
