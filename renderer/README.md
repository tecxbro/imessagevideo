# Rendering an editable iMessage film

From the repository root run `npm ci --prefix renderer`. The locked Remotion version is 4.0.541. Chrome is discovered on macOS; set `CHROME_BINARY` to select an installed Chrome executable elsewhere. Frame arguments on the CLI include both endpoints. Saved intervals use an exclusive end. See the root license notes before production use.

## Approved film

`node renderer/render.mjs --project films/example/project.json --out film.mp4` resolves executable entries against `library/index.json` and the immutable entry snapshot. A project sets `width`, `height`, `frames`, a rational `clock` and a nonempty `actors` array. Every actor has a unique `actor` label, approved `id` and `revision`, absolute `start`, exclusive `end`, serializable `props` and optional `children`. Each imported module default-exports a React component receiving local integer `frame`, `props`, and `children`. Motions wrap component actors; their named children must actually mount. A root that renders no element fails. Pixel-level visibility and fidelity are checked independently during verification.

An optional `assets` array contains `{name,path,sha256}` objects for file-backed content. Modules can read these through Remotion's `staticFile(name)`. `audio` refers to one named asset. `audioMode: "copy-source"` copies the source audio stream unchanged for a whole-project output. Other audio plays on the project clock. Release verification checks timestamps and the audio tail.

The trace beside the media records execution intervals observed from the rendering DOM, source digests, approved revision IDs, props digest, frame range, clock, and the media hash. Rendering and release are separate steps; the release gate must inspect the encoded result. Run `node renderer/test-project.mjs` to exercise approved resolution, tamper rejection and invalid projects.

## Experiments

`node renderer/render.mjs --from 574 --to 674 --out evidence/react/sheet.mp4` renders the entire Poke sheet experiment. Add `--transfer` for different content. Use frames 625 to 645 for the founding row motion. A single-frame PNG uses `--from 633 --out frame.png`. `--composition PatchFixtures` renders Swerdlow fixtures and `--native` selects upstream defaults. These named compositions bypass the approved registry only in staging and always produce candidate traces. No whole donor frames enter the composition. All four restaurants, their text, selection controls, moves, backdrop and sheet surfaces are editable.

## Staging one new entry

Use `node renderer/render.mjs --candidate-project path/to/candidate-project.json --out preview.mp4`. Add a `candidate` property containing the repo-relative descriptor path. At least one actor must use that candidate ID and the literal revision `candidate` or its computed digest. The renderer takes an immutable snapshot through the same binding code as admission, replaces the placeholder with the real revision, imports only that snapshot and approved entries, and saves the bound file digests, `candidateRevision`, execution intervals, and output hash. The normal film command rejects a project that declares a candidate. Changing props for transfer keeps the candidate revision stable.

Set `edition` and `indexSha256` in an existing project to replay the approved edition that supplied its actors when that project was authored. A newer edition does not silently replace them. Both the index and each entry snapshot are verified.

Light rendering is explicit. Apply a `dark` ancestor for a verified dark appearance. Reproducing the archived React/Paper comparison byte-for-byte at the older renderer source revision uses the two saved CLI files under `evidence/react/runtime-4485f289/renderer/` in a disposable checkout; its per-movie traces pin all other inputs. Encoded byte identity additionally depends on Chrome, platform fonts and the encoder.
