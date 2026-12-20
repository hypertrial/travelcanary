// Rows repeat the report citation for every carrier. Compare editions by
// month and kind so a revised source cannot pass on unchanged totals alone.
export function checkSources(study, manifest) {
  const expected = new Map();
  for (const { month, kind, sha256 } of manifest.sources) {
    const key = month + "/" + kind;
    if (expected.has(key) || !/^[a-f0-9]{64}$/.test(sha256))
      throw Error("Invalid publication source " + key);
    expected.set(key, sha256);
  }
  const seen = new Set();
  function check({ month, sha256 }, kind) {
    const key = month + "/" + kind;
    if (!expected.has(key) || expected.get(key) !== sha256 ||
        (kind === "flights" && seen.has(key)))
      throw Error("Original differs from publication: " + key);
    seen.add(key);
  }
  for (const row of study.rows) check(row, "report");
  for (const archive of study.archives) check(archive, "flights");
  for (const key of expected.keys())
    if (!seen.has(key)) throw Error("Missing original: " + key);
}
