# Workflow contracts
| Stage | Output | Gate |
|---|---|---|
| task | 01_任务.json | schema |
| research | 02_资源.md | source provenance |
| questions | 03_疑问.md | no unresolved P0 |
| script | 04_初稿.md | learning objective coverage |
| review | 05_改稿.html, 05_审核意见.json | human review |
| final_script | 06_定稿.md | explicit approval |
| storyboard | 07_分镜.json | scene/objective mapping |
| voice | 08_旁白.mp3 | audio checks |
| alignment | 08_旁白对齐.json | monotonic timestamps |
| timeline | 09_时间轴.json | valid intervals |
| animation | 10_hyperframes/ | project build |
| render | 11_预览.mp4 | render succeeds |
| inspection | 11_质检.json | automated + human checks |
| delivery | output bundle | final approval |

Actual audio timestamps are authoritative; estimated scene durations are planning hints. Re-align after audio edits.
