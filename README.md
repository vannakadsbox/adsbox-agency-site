# video-outbox

Delivery branch for the ADS BOX daily Motion videos made by the scheduled Claude task
(template and runbook: `content-studio/` on the `content-studio` branch of `adsbox-ai-video-studio`).

Push `outbox/<YYYY-MM-DD>/manifest.json` with the video and thumbnail beside it, and the **Telegram send** workflow
sends them to the owner chat using this repo's existing Telegram secrets. This branch is separate from `main`:
the website and its workflows are not affected.

manifest.json: `{"video": "<file>.mp4", "thumbnail": "<file>.jpg", "video_caption": "...", "text": "post caption + notes"}`
(any field may be left out; a manifest with only `text` sends a message).
