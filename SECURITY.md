# Security model and reporting
This is a static-prop workflow for trusted, explicitly selected NVIDIA SimReady packages, not an arbitrary-file sandbox.
- Index/asset network retrieval is explicit. HTTPS and approved Hugging Face host suffixes are required on redirects. A network proxy, DNS, CDN changes and remote service integrity are environmental concerns.
- Use a dedicated local cache controlled by a single trusted OS user. Cooperative process locking, staged writes and symlink/reparse checks do not isolate a malicious concurrent local writer.
- Retained package BOM and receipt must match; thumbnail and simulator runtime directories are excluded. Byte caps apply to both unique transfers and materialized payloads.
- Before USD composition, check all verified USD layer metadata for composition references, reject dependencies outside the verified package, and check textual asset paths. Native USD parsing itself is not sandboxed. Do not process untrusted USD or GLB, or run unreviewed Blender files. Run parsers in a restricted, isolated, nonprivileged environment.
- Do not expose this CLI as a web service; do not run user-submitted paths/URLs.
- Report suspected defects privately to the repository maintainer through an agreed security channel; do not post credentials or exploit details publicly.
- Use `python -m unittest discover -s tests -v` for offline boundary tests.
