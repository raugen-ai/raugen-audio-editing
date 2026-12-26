const { chromium } = require("playwright");
const { spawn, execFileSync } = require("node:child_process"),
  assert = require("node:assert/strict"),
  fs = require("node:fs");
const path = require("node:path"),
  os = require("node:os");
const root = path.resolve(__dirname, "../..");
const python = process.env.PYTHON || (process.platform === "win32" ? "python" : "python3");
const dir = fs.mkdtempSync(path.join(os.tmpdir(), "raugen-audio-"));
const start =
  "from raugen_audio_editing.server import serve; s=serve(0); print(s.server_port,flush=True); s.serve_forever()";
(async () => {
  const py = spawn(python, ["-c", start], { cwd: root, stdio: ["ignore", "pipe", "inherit"] });
  let b;
  try {
    const port = await new Promise((resolve, reject) => {
      py.once("error", reject);
      py.stdout.once("data", (d) => resolve(Number(d)));
      py.once("exit", () => reject(new Error("Server stopped")));
    });
    const url = "http://127.0.0.1:" + port;
    b = await chromium.launch({
      executablePath: process.env.CHROMIUM_PATH || undefined,
    });
    const p = await b.newPage({ viewport: { width: 1440, height: 900 } });
    const errors = [];
    p.on("pageerror", (e) => {
      console.log(e);
      errors.push(e.message);
    });
    p.on("dialog", (e) => e.accept());
    p.setDefaultTimeout(12000);

    const l = (s) => p.locator(s),
      btn = (name) => p.getByRole("button", { name, exact: true }).first(),
      act = (name) => btn(name).click(),
      shot = async (name) => {
        await p.mouse.move(2, 2);
        await p.waitForTimeout(300);
        if (process.env.SCREENSHOT_DIR)
          await p.screenshot({ path: path.join(process.env.SCREENSHOT_DIR, name + ".png"), fullPage: true });
      };
    const save = async (fn, suffix) => {
      const [dl] = await Promise.all([p.waitForEvent("download", { timeout: 16000 }), fn()]);
      const path = dir + "/audio-" + suffix;
      await dl.saveAs(path);
      console.log(path, fs.statSync(path).size);
      return path;
    };
    const source = path.join(dir, "Interview.wav");
    execFileSync(
      python,
      [
        "-c",
        `
import sys
import numpy as np
from pathlib import Path
from raugen_audio_editing import write_wav

t = np.arange(44100 * 12) / 44100
signal = np.random.default_rng(5).normal(0, 0.14, len(t))
signal *= (0.03 + np.sin(t * 4)**2) * (0.6 + 0.35*np.sin(t * 29))
write_wav(Path(sys.argv[1]), np.column_stack((signal, signal)), 44100)
`,
        source,
      ],
      { cwd: root },
    );
    const state = async () => (await p.request.get(url + "/api/state")).json();
    const mix = async () => {
      const response = await p.request.get(url + "/api/mix.wav");
      assert(response.ok());
      return response.body();
    };
    const operation = async (fn, route = "/api/action", status = 200) => {
      const [result] = await Promise.all([p.waitForResponse((r) => r.url() === url + route), fn()]);
      assert.equal(result.status(), status);
      await p.waitForTimeout(80);
    };
    const open = async (pick, file, status = 200) => {
      const [dialog] = await Promise.all([p.waitForEvent("filechooser"), pick()]);
      await operation(() => dialog.setFiles(file), "/api/open", status);
    };
    const field = (label) => p.getByLabel(label, { exact: true });
    const edit = async (label, value) => {
      await field(label).fill(value);
      await operation(() => field(label).press("Enter"));
    };
    const tab = (name) => p.getByRole("tab", { name }).click();
    await p.goto(url);
    await btn("Open").waitFor();
    await open(() => p.keyboard.press("Control+o"), source);
    await edit("Track name", "Dialogue");
    await open(() => act("Import track"), source);
    await edit("Track name", "Room tone");
    await edit("Track gain (dB)", "-14");
    await edit("Pan (−1 to 1)", "0.3");
    await operation(() => l(".audio-track").first().click());
    await operation(() => p.getByRole("combobox", { name: "EQ", exact: true }).selectOption("warm"));
    await operation(() => p.getByRole("combobox", { name: "Compressor", exact: true }).selectOption("voice"));
    const box = await l("canvas").boundingBox();
    const pointer = (ratio) => p.mouse.move(box.x + ratio * box.width, box.y + box.height / 2);
    await pointer(0.2);
    await operation(() => p.mouse.click(box.x + 0.2 * box.width, box.y + box.height / 2));
    await operation(() => act("Split"));
    await tab("Markers & regions");
    await operation(() => act("Add marker"));
    await edit("Rename Marker 1", "First question");
    await pointer(0.32);
    await p.mouse.down();
    await pointer(0.68);
    await operation(() => p.mouse.up());
    await operation(() => act("Selection to region"));
    await edit("Rename Region 1", "Interview excerpt");
    const original = await state();
    assert.equal(original.tracks[0].clips.length, 2);
    assert.equal(original.tracks[1].gain_db, -14);
    assert.equal(original.tracks[1].pan, 0.3);
    const before = await mix();
    const saved = await save(() => p.keyboard.press("Control+s"), "session.raugen-audio");
    await operation(() => act("Delete Interview excerpt"));
    assert.equal((await state()).markers.length, 1);
    await open(() => act("Open"), saved);
    const reopened = await state();
    for (const key of ["tracks", "markers", "selected_clip", "cursor", "selection", "effects"])
      assert.deepEqual(reopened[key], original[key]);
    assert.equal(reopened.can_undo, false);
    assert((await mix()).equals(before));
    await p.waitForFunction(
      (cursor) => Math.abs(document.querySelector("audio").currentTime - cursor) < 0.02,
      original.cursor,
    );
    const range = await p.request.get(url + "/api/mix.wav", { headers: { Range: "bytes=82-119" } });
    assert.equal(range.status(), 206);
    assert((await range.body()).equals(before.subarray(82, 120)));
    await shot("markers");
    await save(() => act("Export regions"), "regions.zip");
    await tab("Edit & effects");
    assert.equal(await p.getByRole("combobox", { name: "EQ", exact: true }).inputValue(), "warm");
    assert.equal(await p.getByRole("combobox", { name: "Compressor", exact: true }).inputValue(), "voice");
    await shot("studio");
    await tab("Convert & export");
    await field("Export selection only").check();
    await p.getByRole("combobox", { name: "WAV bit depth" }).selectOption("24");
    await shot("export");
    const tracks = await save(() => act("Export tracks · ZIP"), "tracks.zip");
    execFileSync(
      python,
      [
        "-c",
        `
import sys, wave
from io import BytesIO
from zipfile import ZipFile
with ZipFile(sys.argv[1]) as archive:
    assert archive.namelist() == ["01 - Dialogue.wav", "02 - Room tone.wav"]
    for entry in archive.namelist():
        with wave.open(BytesIO(archive.read(entry))) as audio:
            assert audio.getsampwidth()==3 and abs(audio.getnframes()/44100-float(sys.argv[2]))<0.0001
`,
        tracks,
        String(original.selection.length),
      ],
      { cwd: root },
    );
    const excerpt = await save(() => act("Export WAV"), "excerpt.wav");
    assert(fs.statSync(excerpt).size < before.length);
    await tab("Edit & effects");
    for (const width of [1024, 390]) {
      await p.setViewportSize({ width, height: 844 });
      await shot("width" + width);
      assert(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    }
    await open(
      () => act("Open"),
      { name: "broken.raugen-audio", mimeType: "application/zip", buffer: Buffer.from("bad") },
      400,
    );
    assert.deepEqual(await state(), reopened);
    await p.setViewportSize({ width: 1440, height: 900 });
    const clip = p.locator(".timeline-clip").first();
    await clip.locator("path[d^=M]").waitFor({ state: "attached" });
    const rect = await clip.boundingBox();
    await p.mouse.move(rect.x + 10, rect.y + 20);
    await p.mouse.down();
    await p.mouse.move(rect.x + 65, rect.y + 20, { steps: 5 });
    await operation(() => p.mouse.up());
    const moved = await state();
    assert(moved.tracks[0].clips[0].at > reopened.tracks[0].clips[0].at);
    await shot("timeline");
    await operation(() => clip.press("ArrowRight"));
    assert((await state()).tracks[0].clips[0].at > moved.tracks[0].clips[0].at);
    assert.deepEqual(errors, []);
    console.log("PASS");
  } finally {
    await b?.close();
    py.kill();
    fs.rmSync(dir, { recursive: true, force: true });
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
