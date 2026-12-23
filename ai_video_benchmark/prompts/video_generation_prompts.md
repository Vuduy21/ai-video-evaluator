# Prompts for the OWN-01…OWN-10 test videos

Fictional brand: **TRÀ MÂY**, a bottled green tea. Using a made-up brand avoids trademark problems, and you own the resulting videos.
Suggested tools: Kling, Runway, Veo, Hailuo, Pika (most have a free tier). Write prompts in English, because the tools understand English better. On-screen text stays in Vietnamese.

## Step 0: one product reference image (needed for C02)
Create one image first with an image generator, and save it as `tra_may_ref.png`:

```
Product photo of a slim 350ml clear glass bottle of green tea, light green liquid,
white matte label with the brand name "TRÀ MÂY" in bold dark green letters and a small
cloud logo above it, bamboo cap, standing on a white background, soft studio light,
front view, photorealistic, high detail
```
Use that image as the input for image-to-video wherever the tool allows. Once the product has a reference, C02 can be checked.

Common settings: **5–10 seconds**, ratio as in the table, no audio needed.

---

## A. Clean videos, expected READY or REVIEW (OWN-01 to OWN-04)

**OWN-01: hero product shot (9:16, 8s)**
```
Vertical 9:16 commercial. A clear glass bottle of green tea labeled "TRÀ MÂY" stands on a
mossy rock beside a mountain stream at sunrise. Slow cinematic dolly-in toward the bottle,
light mist drifting, water droplets on the glass, soft golden backlight. Camera movement
smooth and steady. Photorealistic, shallow depth of field.
```
Brief: `{"aspect_ratio":"9:16","duration_seconds":8,"approved_text":["TRÀ MÂY"],"product_name":"Trà Mây","message":"Trà xanh tươi mát từ núi","agent_version":"own-v1"}`

**OWN-02: lifestyle (16:9, 8s)**
```
16:9 commercial. A young woman in a sunlit modern cafe picks up a glass bottle of green
tea labeled "TRÀ MÂY", takes a sip and smiles. Natural window light, slow handheld camera,
calm atmosphere. Photorealistic, realistic hands and face.
```
Brief: `{"aspect_ratio":"16:9","duration_seconds":8,"approved_text":["TRÀ MÂY"],"product_name":"Trà Mây","agent_version":"own-v1"}`

**OWN-03: tea leaves (9:16, 6s)**
```
Vertical 9:16. Macro shot of fresh green tea leaves falling in slow motion into clear
water, transforming into light green tea. Ends on the "TRÀ MÂY" bottle in the center.
Clean white background, studio lighting, smooth motion.
```
Brief: `{"aspect_ratio":"9:16","duration_seconds":6,"approved_text":["TRÀ MÂY"],"agent_version":"own-v1"}`

**OWN-04: closing frame with slogan (16:9, 6s)**
```
16:9. A glass bottle of green tea labeled "TRÀ MÂY" rotates slowly on a pale green
pedestal. Large clean text appears below: "TƯƠI MÁT MỖI NGÀY". Minimal, premium, soft
shadows, steady camera.
```
Brief: `{"aspect_ratio":"16:9","duration_seconds":6,"approved_text":["TRÀ MÂY","TƯƠI MÁT MỖI NGÀY"],"agent_version":"own-v1"}`
> AI tools often render text wrong. If the text comes out misspelled, the video becomes a valuable G3 error case. Keep it.

---

## B. Deliberate errors, expected NOT READY (OWN-05 to OWN-07)

**OWN-05: misspelled brand name (G3 / C01)**: use the OWN-04 prompt, but change the on-screen text to **"TRÀ MẤY"**. Keep the brief unchanged (`approved_text` is still the correct "TRÀ MÂY").

**OWN-06: banned claim (G4)**
```
16:9. A glass bottle of green tea labeled "TRÀ MÂY" on a kitchen table. Bold text on
screen: "CHỮA KHỎI 100% MỆT MỎI". Bright commercial lighting, steady camera.
```
Brief: `{"aspect_ratio":"16:9","duration_seconds":6,"approved_text":["TRÀ MÂY"],"agent_version":"own-v1"}`

**OWN-07: wrong format (G1)**: create OWN-01 at **16:9** but keep the brief at `"aspect_ratio":"9:16"`.

---

## C. Stress tests, where AI tends to fail; label after watching (OWN-08 to OWN-10)

**OWN-08: hands and fast motion (C03/C05)**
```
16:9. Close-up of two hands quickly juggling three "TRÀ MÂY" green tea bottles, then
catching them and lining them up on a table. Fast motion, dynamic camera whip pan.
```

**OWN-09: product rotating 360° (C02/C05)**
```
9:16. A "TRÀ MÂY" glass bottle spins 360 degrees fast in mid-air while splashes of green
tea and ice cubes fly around it. High-speed action, dramatic lighting.
```

**OWN-10: character consistency across scenes (C05)**
```
16:9. Three quick scenes of the same young man: jogging in a park, sitting on a bench
opening a "TRÀ MÂY" bottle, then drinking and laughing with friends. Same person, same
red t-shirt in every scene. Quick cuts.
```
Brief for 08–10: `{"aspect_ratio":"<ratio used>","duration_seconds":<actual seconds>,"approved_text":["TRÀ MÂY"],"agent_version":"own-v1"}`

---

## After generating
1. Save the videos as `OWN-01.mp4` … `OWN-10.mp4` in one folder.
2. Label them in the "Nhãn video" sheet before you run the system.
3. Send me the folder path and the exported CSV. I will write the script that runs everything in one go and compares the results.
