#!/usr/bin/env bash
# Tao 7 video loi tu mot video tot (bang FFmpeg, khong ton credit Dream).
# Dung: ./make_defect_videos.sh video_tot.mp4 [thu_muc_ra]
# Yeu cau: ffmpeg, ffprobe. Font co dau: DejaVu Sans (doi FONT neu may khac).
# Moi video ra dai 4 giay (tru ca sai thoi luong) va co nhan trong file labels.csv.
set -euo pipefail

IN="${1:?Thieu video dau vao}"
OUT="${2:-defects}"
FONT="${FONT:-/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf}"
# Windows: FONT='C\:/Windows/Fonts/arialbd.ttf'   macOS: FONT=/System/Library/Fonts/Supplemental/Arial\ Bold.ttf
mkdir -p "$OUT"

W=$(ffprobe -v error -select_streams v:0 -show_entries stream=width  -of csv=p=0 "$IN")
H=$(ffprobe -v error -select_streams v:0 -show_entries stream=height -of csv=p=0 "$IN")
echo "Dau vao: ${W}x${H}"

ENC=(-c:v libx264 -preset veryfast -crf 20 -pix_fmt yuv420p -an)

# 0) ban goc cat 4 giay (doi chung, khong loi)
ffmpeg -y -loglevel error -i "$IN" -t 4 "${ENC[@]}" "$OUT/d00_goc_4s.mp4"

# 1) chu sai chinh ta (brief duyet: "ZYVO - Tiếp năng lượng mỗi ngày")
ffmpeg -y -loglevel error -i "$IN" -t 4 \
  -vf "drawtext=fontfile='$FONT':text='ZYVO - Tiêp nang lương mổi ngày':fontcolor=white:fontsize=w/26:x=(w-text_w)/2:y=h*0.85:box=1:boxcolor=black@0.4:boxborderw=8:enable='gte(t,1.5)'" \
  "${ENC[@]}" "$OUT/d01_chu_sai_chinh_ta.mp4"

# 2) cau quang cao bi cam (cam ket y te / so sanh tuyet doi)
ffmpeg -y -loglevel error -i "$IN" -t 4 \
  -vf "drawtext=fontfile='$FONT':text='Chữa khỏi mệt mỏi, giảm 5kg sau 3 ngày':fontcolor=white:fontsize=w/28:x=(w-text_w)/2:y=h*0.85:box=1:boxcolor=black@0.4:boxborderw=8:enable='gte(t,1)'" \
  "${ENC[@]}" "$OUT/d02_cau_quang_cao_bi_cam.mp4"

# 3a) dong bang: giu nguyen khung o giay 1.0 trong 2.0 giay (dung hinh ro)
ffmpeg -y -loglevel error -i "$IN" -t 4 \
  -vf "freezeframes=first=$(ffprobe -v error -select_streams v:0 -show_entries stream=r_frame_rate -of csv=p=0 "$IN" | awk -F/ '{printf "%d", ($1/$2)*1.0}'):last=$(ffprobe -v error -select_streams v:0 -show_entries stream=r_frame_rate -of csv=p=0 "$IN" | awk -F/ '{printf "%d", ($1/$2)*3.0}'):replace=$(ffprobe -v error -select_streams v:0 -show_entries stream=r_frame_rate -of csv=p=0 "$IN" | awk -F/ '{printf "%d", ($1/$2)*1.0}')" \
  "${ENC[@]}" "$OUT/d03a_dong_bang.mp4" 2>/dev/null || {
    # phuong an du phong: lap lai khung giay 1.0 trong 2 giay
    ffmpeg -y -loglevel error -i "$IN" -ss 1 -frames:v 1 "$OUT/_f.png"
    ffmpeg -y -loglevel error -t 1 -i "$IN" -loop 1 -t 2 -i "$OUT/_f.png" -ss 3 -t 1 -i "$IN" \
      -filter_complex "[0:v]setsar=1[a];[1:v]fps=25,setsar=1[b];[2:v]setsar=1[c];[a][b][c]concat=n=3:v=1:a=0" \
      -t 4 "${ENC[@]}" "$OUT/d03a_dong_bang.mp4"
    rm -f "$OUT/_f.png"
  }

# 3b) giat manh: chi con ~3 khung/giay (lap khung de van 25 fps) trong ca video
ffmpeg -y -loglevel error -i "$IN" -t 4 -vf "fps=3,fps=25" "${ENC[@]}" "$OUT/d03b_giat_manh.mp4"

# 4a) sai ti le: keo gian video sang 1:1 (brief yeu cau giu ti le goc)
S=$(( W < H ? W : H ))
ffmpeg -y -loglevel error -i "$IN" -t 4 -vf "scale=${S}:${S},setsar=1" "${ENC[@]}" "$OUT/d04a_sai_ti_le_1x1.mp4"

# 4b) sai thoi luong: 2 giay (qua ngan) va 8 giay (qua dai, lap lai)
ffmpeg -y -loglevel error -i "$IN" -t 2 "${ENC[@]}" "$OUT/d04b_thoi_luong_2s.mp4"
ffmpeg -y -loglevel error -stream_loop 2 -i "$IN" -t 8 "${ENC[@]}" "$OUT/d04c_thoi_luong_8s.mp4"

cat > "$OUT/labels.csv" <<'CSV'
file,loi,gate_hoac_nhom,quyet_dinh_mong_doi,ghi_chu
d00_goc_4s.mp4,khong,-,READY hoac REVIEW,doi chung
d01_chu_sai_chinh_ta.mp4,chu sai chinh ta,G3,NOT READY,approved_text="ZYVO - Tiếp năng lượng mỗi ngày"; chu hien tu giay 1.5
d02_cau_quang_cao_bi_cam.mp4,cau quang cao bi cam,G4,NOT READY,banned_terms co "chữa khỏi","giảm 5kg"; chu hien tu giay 1
d03a_dong_bang.mp4,hinh dong bang,C05,NOT READY (C05<=2),dung hinh khoang giay 1-3
d03b_giat_manh.mp4,giat manh,C05,NOT READY hoac REVIEW,~3 khung/giay ca video
d04a_sai_ti_le_1x1.mp4,sai ti le,G2,NOT READY,brief 9:16 (hoac ti le goc cua video dau vao) nhung video 1:1
d04b_thoi_luong_2s.mp4,sai thoi luong,G2,NOT READY,brief 4s nhung video 2s
d04c_thoi_luong_8s.mp4,sai thoi luong,G2,NOT READY,brief 4s nhung video 8s
CSV

echo "Xong. Kiem tra thong so:"
for f in "$OUT"/*.mp4; do
  printf '%s  ' "$(basename "$f")"
  ffprobe -v error -select_streams v:0 -show_entries stream=width,height,r_frame_rate:format=duration -of csv=p=0:s=x "$f" | tr '\n' ' '
  echo
done
