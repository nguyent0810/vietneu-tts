# Bản đồ mã đời trước (phân tích tĩnh)

Tổng cộng 131 module `.py` ở gốc repo. Với tới được từ điểm vào đang dùng: 128 module (51242 dòng). Chưa thấy dùng: 3 module (753 dòng).

Đây là phân tích tĩnh từ đồ thị import, **chưa phải kết luận xoá**. Không thấy được nạp động (`importlib`, tên ghép chuỗi), lệnh gõ tay, hay module chỉ được `creator_v2/` gọi. Mỗi module phải được Lead kênh liên quan xác nhận trước khi tách job test hay đụng tới.

Điểm vào dùng để xuất phát: `Makefile`, `deploy`, `.github`, `pipelines`, `tools`, `docs/ops`, `.claude/skills`, `scripts`.

## Chưa thấy dùng, theo cụm tên

| Cụm | Số module | Số dòng | Module |
|---|---:|---:|---|
| `tiktok_*` | 2 | 469 | `tiktok_auth`, `tiktok_upload` |
| `make_*` | 1 | 284 | `make_video` |

## Đang dùng nhưng bằng chứng yếu (nên soát tay trước)

- 16 module chỉ được `tools/` hoặc `scripts/` gọi tên, không có Makefile, deploy, workflow, pipelines, runbook hay skill nào nhắc: `asset_safety`, `hf_ambience`, `hf_asr_check`, `hf_depth`, `hf_evidence`, `hf_foley`, `hf_long_thumbnail`, `hf_openbeelden`, `hf_openverse`, `hf_tone`, `hf_vibe`, `hf_voice`, `short_batch_runner`, `stock_image`, `twice_weekly_batch`, `youtube_auth`
- 78 module không được điểm vào nào gọi trực tiếp, chỉ với tới nhờ import của module khác: `_short_tts_render`, `agy_image_client`, `asset_generation`, `batch_orchestration`, `bgm_tracks`, `cl_case_batch`, `cl_case_generation`, `cl_claim_exposure_gate`, `cl_claim_ledger`, `cl_risk_gate`, `cl_risk_gate_lifecycle`, `cl_risk_gate_orchestrator`, `cl_risk_gate_verification`, `cl_story_fact_pack`, `cl_story_plan_and_generation`, `codex_image_client`, `comfyui_client`, `content_categories`, `content_repo`, `content_review`, `content_seo`, `creative_director`, `criminal_law_provenance_generator`, `criminal_law_short_generator`, `criminal_law_storytelling_phase_a`, `cursor_image_client`, `director_bible`, `domain_creative_profiles`, `drive_utils`, `duplicate_check`, `educational_short_generator`, `element_color_short_generator`, `external_bin`, `final_mix_lock`, `finalize_episode`, `font_glyph_check`, `generate_symbol_assets`, `hf_align`, `hf_director`, `hf_figure_contract`, `hf_geo`, `hf_geo_region`, `hf_long_retention`, `hf_relic`, `hf_short_retention`, `hf_sound`, `lich_hoang_dao_generator`, `long_batch_runner`, `mix_bgm`, `playlist_mapping`, `process_drive_queue`, `process_short_queue`, `process_topics`, `record_existing_upload`, `registry_lock`, `render_engine`, `render_natural`, `render_short`, `rotation_state`, `run_cl_storytelling_phase_a`, `short_content_planner`, `short_content_review`, `short_judge_panel_engine`, `short_segment_discovery`, `short_seo`, `storytelling_short_generator`, `studio_cine_v3`, `thumbnail_generator`, `topic_bank`, `trending_short_generator`, `tts_lexicon`, `twelve_gods_short_generator`, `typography_render`, `video_tool_bridge`, `western_zodiac_short_generator`, `youtube_analytics`, `youtube_sync`, `zodiac_short_generator`

## Đang dùng

| Module | Số dòng | Được gọi từ |
|---|---:|---|
| `_short_tts_render` | 327 | qua import của module khác |
| `agy_image_client` | 73 | qua import của module khác |
| `asset_generation` | 477 | qua import của module khác |
| `asset_safety` | 254 | tools |
| `audio_script_rules` | 77 | pipelines |
| `batch_orchestration` | 177 | qua import của module khác |
| `bgm_tracks` | 255 | qua import của module khác |
| `cl_case_batch` | 190 | qua import của module khác |
| `cl_case_generation` | 336 | qua import của module khác |
| `cl_claim_exposure_gate` | 689 | qua import của module khác |
| `cl_claim_ledger` | 778 | qua import của module khác |
| `cl_risk_gate` | 1679 | qua import của module khác |
| `cl_risk_gate_lifecycle` | 968 | qua import của module khác |
| `cl_risk_gate_orchestrator` | 303 | qua import của module khác |
| `cl_risk_gate_verification` | 1172 | qua import của module khác |
| `cl_story_fact_pack` | 219 | qua import của module khác |
| `cl_story_plan_and_generation` | 257 | qua import của module khác |
| `codex_image_client` | 83 | qua import của module khác |
| `comfyui_client` | 170 | qua import của module khác |
| `content_categories` | 79 | qua import của module khác |
| `content_repo` | 439 | qua import của module khác |
| `content_review` | 225 | qua import của module khác |
| `content_seo` | 370 | qua import của module khác |
| `creative_director` | 1367 | qua import của module khác |
| `criminal_law_provenance_generator` | 108 | qua import của module khác |
| `criminal_law_short_generator` | 202 | qua import của module khác |
| `criminal_law_storytelling_phase_a` | 817 | qua import của module khác |
| `cursor_image_client` | 83 | qua import của module khác |
| `director_bible` | 390 | qua import của module khác |
| `domain_creative_profiles` | 534 | qua import của module khác |
| `drive_utils` | 59 | qua import của module khác |
| `duplicate_check` | 355 | qua import của module khác |
| `educational_short_generator` | 159 | qua import của module khác |
| `element_color_short_generator` | 134 | qua import của module khác |
| `external_bin` | 234 | qua import của module khác |
| `final_mix_lock` | 147 | qua import của module khác |
| `finalize_episode` | 151 | qua import của module khác |
| `font_glyph_check` | 100 | qua import của module khác |
| `generate_symbol_assets` | 252 | qua import của module khác |
| `hf_align` | 112 | qua import của module khác |
| `hf_ambience` | 951 | tools |
| `hf_asr_check` | 222 | tools |
| `hf_batch_render` | 2998 | .claude, tools |
| `hf_brief` | 455 | .claude, scripts, tools |
| `hf_cleanup` | 225 | docs, scripts |
| `hf_commons` | 199 | .claude, pipelines, tools |
| `hf_coverage` | 317 | docs, pipelines, tools |
| `hf_depth` | 147 | tools |
| `hf_director` | 574 | qua import của module khác |
| `hf_evidence` | 272 | tools |
| `hf_extmedia` | 632 | .claude, tools |
| `hf_figure_contract` | 206 | qua import của module khác |
| `hf_foley` | 891 | tools |
| `hf_geo` | 614 | qua import của module khác |
| `hf_geo_region` | 316 | qua import của module khác |
| `hf_kinhdich` | 108 | .claude |
| `hf_long_retention` | 552 | qua import của module khác |
| `hf_long_thumbnail` | 172 | tools |
| `hf_media_sheet` | 190 | .claude |
| `hf_motion_v2` | 331 | .claude |
| `hf_museum` | 533 | .claude, tools |
| `hf_music` | 376 | .claude, pipelines, tools |
| `hf_novelty` | 123 | .claude |
| `hf_openbeelden` | 367 | tools |
| `hf_openverse` | 148 | tools |
| `hf_pace_profile` | 121 | .claude, tools |
| `hf_pdvideo` | 682 | .claude, docs, tools |
| `hf_qa` | 1552 | .claude, tools |
| `hf_realm` | 297 | .claude |
| `hf_relic` | 176 | qua import của module khác |
| `hf_sfx` | 223 | .claude |
| `hf_short_retention` | 37 | qua import của module khác |
| `hf_shorts_report` | 114 | .claude, docs |
| `hf_showreel` | 290 | .claude |
| `hf_slots` | 168 | .claude |
| `hf_sound` | 716 | qua import của module khác |
| `hf_stockvideo` | 358 | .claude, tools |
| `hf_style_demo` | 419 | .claude |
| `hf_style_suggest` | 392 | .claude, tools |
| `hf_sutta` | 101 | .claude, docs |
| `hf_tone` | 502 | tools |
| `hf_trends` | 128 | .claude, scripts |
| `hf_upscale` | 287 | docs, tools |
| `hf_vibe` | 640 | tools |
| `hf_voice` | 530 | tools |
| `hyperframes_bridge` | 3734 | .claude, tools |
| `lich_hoang_dao_generator` | 162 | qua import của module khác |
| `long_batch_runner` | 736 | qua import của module khác |
| `long_script_lint` | 1423 | .claude, docs, tools |
| `mix_bgm` | 126 | qua import của module khác |
| `playlist_mapping` | 58 | qua import của module khác |
| `process_drive_queue` | 183 | qua import của module khác |
| `process_short_queue` | 200 | qua import của module khác |
| `process_topics` | 264 | qua import của module khác |
| `record_existing_upload` | 254 | qua import của module khác |
| `registry_lock` | 359 | qua import của module khác |
| `render_engine` | 447 | qua import của module khác |
| `render_natural` | 57 | qua import của module khác |
| `render_short` | 323 | qua import của module khác |
| `rotation_state` | 146 | qua import của module khác |
| `run_cl_storytelling_phase_a` | 127 | qua import của module khác |
| `seo_check` | 211 | pipelines, tools |
| `short_batch_runner` | 1325 | scripts |
| `short_content_planner` | 97 | qua import của module khác |
| `short_content_review` | 143 | qua import của module khác |
| `short_judge_panel_engine` | 304 | qua import của module khác |
| `short_segment_discovery` | 164 | qua import của module khác |
| `short_seo` | 123 | qua import của module khác |
| `short_upload` | 36 | pipelines, tools |
| `stock_image` | 217 | tools |
| `storytelling_short_generator` | 159 | qua import của module khác |
| `studio` | 928 | .claude, pipelines, tools |
| `studio_cine_v3` | 172 | qua import của module khác |
| `thumbnail_generator` | 227 | qua import của module khác |
| `topic_bank` | 122 | qua import của module khác |
| `trending_short_generator` | 415 | qua import của module khác |
| `tts_lexicon` | 103 | qua import của module khác |
| `twelve_gods_short_generator` | 141 | qua import của module khác |
| `twice_weekly_batch` | 349 | scripts |
| `typography_render` | 148 | qua import của module khác |
| `video_tool_bridge` | 133 | qua import của module khác |
| `western_zodiac_short_generator` | 135 | qua import của module khác |
| `youtube_analytics` | 94 | qua import của module khác |
| `youtube_auth` | 227 | scripts, tools |
| `youtube_catalog` | 539 | pipelines, tools |
| `youtube_sync` | 986 | qua import của module khác |
| `youtube_upload` | 538 | .claude, tools |
| `zodiac_short_generator` | 154 | qua import của module khác |

## Test ở gốc repo (`tests/` và `test_*.py` phẳng) theo module nó import

| Loại | Số file | Số dòng |
|---|---:|---:|
| Chỉ import mã chưa thấy dùng | 0 | 0 |
| Import ít nhất một module đang dùng | 215 | 51303 |
| Không import module gốc nào | 108 | 16838 |

### Test chỉ import mã chưa thấy dùng

(không có)
