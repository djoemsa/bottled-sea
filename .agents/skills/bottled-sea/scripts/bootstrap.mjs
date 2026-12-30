import { createHash } from "node:crypto";
import {
  readFileSync,
  copyFileSync,
  mkdirSync,
  existsSync,
  realpathSync,
  lstatSync,
  renameSync,
  mkdtempSync,
  rmSync,
} from "node:fs";
import { join, dirname, relative } from "node:path";
import { fileURLToPath } from "node:url";
import { homedir } from "node:os";
import { execFileSync, spawnSync } from "node:child_process";
const source = fileURLToPath(new URL("../runtime/", import.meta.url));
const files = ["package-lock.json", "package.json", "bottled-sea.mjs"];
const hash = createHash("sha256");
for (const name of files) hash.update(readFileSync(join(source, name)));
const cache = join(homedir(), ".bottled-sea", "runtime");
const dest = join(cache, hash.digest("hex"));
function windowsACL(dir, apply = false) {
  const system = join(process.env.SystemRoot, "System32");
  const sid = execFileSync(
    join(system, "whoami.exe"),
    ["/user", "/fo", "csv", "/nh"],
    { encoding: "utf8" },
  ).match(/S-1-[\d-]+/)?.[0];
  if (!sid) throw Error("Cannot determine Windows user");
  if (apply)
    execFileSync(
      join(system, "icacls.exe"),
      [dir, "/inheritance:r", "/grant:r", "*" + sid + ":(OI)(CI)F"],
      { stdio: "pipe" },
    );
  const ps = join(system, "WindowsPowerShell", "v1.0", "powershell.exe");
  const script = `$a=[System.IO.Directory]::GetAccessControl($env:BOTTLED_DIR)
 $sid=$env:BOTTLED_SID
 $trusted=@($sid,'S-1-5-18','S-1-5-32-544')
 if($a.GetOwner([System.Security.Principal.SecurityIdentifier]).Value -notin $trusted){exit 1}
 foreach($r in $a.GetAccessRules($true,$true,[System.Security.Principal.SecurityIdentifier])){
 if($r.AccessControlType -eq 'Allow' -and $r.IdentityReference.Value -notin $trusted){exit 1}
 }`;
  execFileSync(ps, ["-NoProfile", "-NonInteractive", "-Command", script], {
    env: {
      ...process.env,
      BOTTLED_DIR: dir,
      BOTTLED_SID: sid,
    },
    stdio: "pipe",
    timeout: 10000,
    windowsHide: true,
  });
}
function check(dir, apply = false) {
  const st = lstatSync(dir);
  if (
    !st.isDirectory() ||
    relative(dir, realpathSync(dir)) ||
    (process.platform !== "win32" &&
      (st.uid !== process.getuid() || st.mode & 0o022))
  )
    throw Error("Unsafe runtime cache");
  if (process.platform === "win32") windowsACL(dir, apply);
}
for (const dir of [dirname(cache), cache]) {
  const fresh = !existsSync(dir);
  if (fresh) mkdirSync(dir, { mode: 0o700 });
  check(dir, fresh);
}
if (!existsSync(dest)) {
  const tmp = mkdtempSync(join(cache, "install-"));
  check(tmp, true);
  for (const name of files) copyFileSync(join(source, name), join(tmp, name));
  const npm = join(
    dirname(process.execPath),
    "node_modules/npm/bin/npm-cli.js",
  );
  const windows = process.platform === "win32";
  try {
    execFileSync(
      windows ? process.execPath : "npm",
      [
        ...(windows ? [npm] : []),
        "ci",
        "--ignore-scripts",
        "--no-audit",
        "--no-fund",
      ],
      { cwd: tmp, stdio: ["ignore", 2, 2] },
    );
    renameSync(tmp, dest);
  } catch (e) {
    rmSync(tmp, { recursive: true, force: true });
    if (!existsSync(dest)) throw e;
  }
}
check(dest);
check(join(dest, "node_modules"));
for (const name of files) {
  const file = join(dest, name);
  if (
    !lstatSync(file).isFile() ||
    !readFileSync(file).equals(readFileSync(join(source, name)))
  )
    throw Error("Runtime cache mismatch");
}
const child = spawnSync(
  process.execPath,
  [join(dest, "bottled-sea.mjs"), ...process.argv.slice(2)],
  { stdio: "inherit" },
);
process.exitCode = child.status ?? 1;
