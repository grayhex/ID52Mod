# Working on ID52Mod

Target the original Icom ID-52A and ID-52E. Verify the model and DAT SHA-256 before drawing conclusions about a release.

- Read [the baseline](docs/research-1.27.md), [research log](docs/RESEARCH_LOG.md) and [roadmap](ROADMAP.md) before starting a new experiment.
- Use the existing checkout in an isolated cloud task. Put originals, decoded images, generated previews, Ghidra projects and experiment output in a private temporary directory or the ignored `work/` directory.
- Commit source, tests, documentation and derived manifests. Keep original firmware, decoded proprietary binaries, and extracted images out of Git and PRs. Keep third-party notices when reusing licensed code.
- Preserve the positional CLI `python3 tools/id52_unpack.py SOURCE OUTDIR` and its manifest schema. Use Python 3.10 or later and run `python3 -m unittest discover -s tests -v`.
- Report the input hash, release, offset space, byte order, commands and competing explanations for each result. Distinguish exact byte observations, inferences, and unknowns. Log negative results so they can be checked without repeating the search.
- The toolkit may unpack and verify official firmware, experiment with codecs in memory, and locally build experimental beta `.dat` images in `work/` (never committed to Git or PRs) using corroborated UI resource boundaries and verified rollback-safe Bank-0/Bank-1 version markers. On official release `1.27` (Beta 4+), strictly non-RF, non-TX, non-calibration, non-boot-block native RX executable code patches are owner-authorized when gated by a boot Safe Mode kill-switch (bypassing all custom hooks to stock code), verified via isolated RX execution and headless Ghidra disassembly, and validated by radio-exact forward/rollback simulation. UI-only builds remain compatible with official `1.26` and `1.27`. Keep RF behavior, transmit limits, calibration, resident boot-block bytes (`0xffffe000`–`0xffffffff`), update authenticity, and safety mechanisms out of modification work. P2 requires corroborated UI resource boundaries.
- Keep code and project documentation in English. Submit changes through a pull request.
