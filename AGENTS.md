# Working on ID52Mod

Target the original Icom ID-52A and ID-52E. Verify the model and DAT SHA-256 before drawing conclusions about a release.

- Read [the baseline](docs/research-1.27.md), [research log](docs/RESEARCH_LOG.md) and [roadmap](ROADMAP.md) before starting a new experiment.
- Use the existing checkout in an isolated cloud task. Put originals, decoded images, generated previews, Ghidra projects and experiment output in a private temporary directory or the ignored `work/` directory.
- Commit source, tests, documentation and derived manifests. Keep original firmware, decoded proprietary binaries, and extracted images out of Git and PRs. Keep third-party notices when reusing licensed code.
- Preserve the positional CLI `python3 tools/id52_unpack.py SOURCE OUTDIR` and its manifest schema. Use Python 3.10 or later and run `python3 -m unittest discover -s tests -v`.
- Report the input hash, release, offset space, byte order, commands and competing explanations for each result. Distinguish exact byte observations, inferences, and unknowns. Log negative results so they can be checked without repeating the search.
- Keep this phase offline. The toolkit may unpack and verify official firmware and experiment with codecs in memory. Keep RF behavior, transmit limits, calibration, update authenticity and safety mechanisms out of modification work. P2 requires corroborated UI resource boundaries.
- Keep code and project documentation in English. Submit changes through a pull request.
