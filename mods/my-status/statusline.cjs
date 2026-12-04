// Claude Code status line command (run with node, not loaded by Herdr): saves the plan usage from
// the payload Claude Code passes on stdin (`rate_limits`: the 5-hour and weekly windows) to
// ~/.config/herdr-app/data/my-status/usage.json, which the status bar's usage item reads. Then it
// runs the next status line command, if one is given, with the same input and prints its output
// (Claude Code takes only one status line command, and Orca's was already there).
//
// ~/.claude/settings.json:
//   "statusLine": { "type": "command",
//     "command": "node \"C:/Users/<you>/.config/herdr-app/mods/my-status/statusline.cjs\" \"<next command>\"" }
const fs = require("fs");
const path = require("path");
const os = require("os");
const { spawnSync } = require("child_process");

const home = process.env.HERDR_APP_HOME || path.join(os.homedir(), ".config", "herdr-app");
const dir = path.join(home, "data", "my-status");

// Several Claudes can write at once: write a temp file, then rename it over the old one.
function save(name, data) {
  fs.mkdirSync(dir, { recursive: true });
  const tmp = path.join(dir, `${name}.${process.pid}.tmp`);
  fs.writeFileSync(tmp, JSON.stringify(data));
  // On Windows the rename fails while a reader (Herdr) has the file open: then just write it.
  try { fs.renameSync(tmp, path.join(dir, name)); } catch {
    try { fs.writeFileSync(path.join(dir, name), JSON.stringify(data)); } catch {}
    try { fs.unlinkSync(tmp); } catch {}
  }
}

// Every local Claude writes the file, and they don't agree: a fresh session's payload can lack
// `five_hour`, and an older one can carry a lower % for the same window (seen 2026-12-04: one said
// wk 4% with no 5h, another a second later 5h 22% · wk 10%, same `resets_at`). So merge with what
// is saved: a window the payload lacks stays until it resets, and within one window (same
// `resets_at`) the higher % wins, as usage only grows until the reset.
function mergeLimits(next) {
  let old = {};
  try { old = JSON.parse(fs.readFileSync(path.join(dir, "usage.json"), "utf8")).rate_limits ?? {}; } catch {}
  const now = Date.now() / 1000;
  const out = { ...next };
  for (const [key, was] of Object.entries(old)) {
    const cur = next[key];
    if (!was || typeof was !== "object") continue;
    if (!cur) {
      if (typeof was.resets_at === "number" && was.resets_at > now) out[key] = was;
    } else if (was.resets_at === cur.resets_at && typeof was.used_percentage === "number"
      && typeof cur.used_percentage === "number" && was.used_percentage > cur.used_percentage) {
      out[key] = { ...cur, used_percentage: was.used_percentage };
    }
  }
  return out;
}

const chunks = [];
process.stdin.on("data", (c) => chunks.push(c));
process.stdin.on("end", () => {
  const input = Buffer.concat(chunks);
  try {
    const p = JSON.parse(input.toString("utf8"));
    if (p.rate_limits) save("usage.json", { at: Date.now(), rate_limits: mergeLimits(p.rate_limits), model: p.model?.display_name ?? null, version: p.version ?? null });
    // How big each model's context window is, for the chat's context item (claude-chat): the
    // transcript it reads has the tokens used, not the window. windows.json = { "<model id>": tokens },
    // under the id as given and without a "[1m]"-style suffix (the transcript names models without).
    const size = p.context_window?.context_window_size, id = p.model?.id;
    if (size > 0 && typeof id === "string") {
      let known = {};
      try { known = JSON.parse(fs.readFileSync(path.join(dir, "windows.json"), "utf8")); } catch {}
      const bare = id.replace(/\[.*$/, "");
      if (known[id] !== size || known[bare] !== size) save("windows.json", { ...known, [id]: size, [bare]: size });
    }
  } catch {} // never break the status line
  const next = process.argv[2];
  if (next) {
    const r = spawnSync(next, { input, shell: true, encoding: "utf8", timeout: 8000, windowsHide: true });
    if (r.stdout) process.stdout.write(r.stdout);
  }
});
