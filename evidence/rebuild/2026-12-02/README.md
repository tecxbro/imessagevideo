# December 2 rebuild research

Start with the [research notes](research-notes.md), [source reading register](source-reading-register.tsv), [donor identities](donor-identity.tsv), and [per-frame measurements](frame-errors.tsv). File inspection methods and incomplete manual reading are individually labeled. The [submitted audit](motion-library-audit.json) is a lead list. Its labels confer no approval. The [Poke strip](poke-selection-filmstrip.png) and [source clip](poke-selection-source.mp4) show the measured event at donor frame 633.

From this directory verify the original packet and all additional evidence files:

```sh
shasum -a 256 -c SHA256SUMS
ffprobe -v error -select_streams v:0 -show_entries stream=width,height,avg_frame_rate,nb_frames -of csv=p=0 poke-selection-source.mp4
```

From the repository root, verify recovery of the six archived source files without accessing the original Mac. Fetch the archive ref first when using a shallow checkout:

```sh
git fetch origin tag archive/pre-rebuild-2026-12-02
python3 evidence/rebuild/2026-12-02/verify-donors.py
```

To reproduce the Poke selection clip, set SOURCE to the verified Poke donor:

```sh
ffmpeg -v error -i "$SOURCE" -vf 'trim=start_frame=625:end_frame=646,setpts=N*1001/(30000*TB)' -an -fps_mode cfr -r 30000/1001 -frames:v 21 -c:v libx264 -crf 13 -video_track_timescale 30000 -movflags +faststart /tmp/poke-selection-test.mp4
```

The source frame indices and decoded dimensions are the comparison contract. Encoder versions can produce different MP4 bytes.
