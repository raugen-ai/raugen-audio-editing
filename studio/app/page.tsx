"use client";

import { useCallback, useEffect, useRef, useState, type MouseEvent } from "react";
import { ThemeToggle, useTheme } from "./theme";

type Clip = { id: string; start: number; end: number; at: number; gain_db: number; reverse: boolean };
type Track = { id: string; name: string; mute: boolean; solo: boolean; clips: Clip[] };
type Marker = { id: string; time: number; name: string; end: number | null };
type State = {
  file_name: string;
  has_audio: boolean;
  duration: number;
  duration_label: string;
  sample_rate: number;
  channels: number;
  cursor: number;
  selection: { start: number; end: number; length: number } | null;
  selected_clip: string | null;
  clip: { id: string; gain_db: number; reverse: boolean } | null;
  can_undo: boolean;
  can_redo: boolean;
  effects: { gain_db: number; fade_in: number; fade_out: number };
  tracks: Track[];
  markers: Marker[];
  formats: string[];
  format_labels: Record<string, string>;
  bitrates: Record<string, number[]>;
  sample_rates: number[];
  wav_bit_depths: number[];
  eq_presets: string[];
  compressor_presets: string[];
  revision: number;
};

async function readError(response: Response) {
  try {
    const data = await response.json();
    return data.error || response.statusText;
  } catch {
    return response.statusText;
  }
}

export default function Page() {
  const [state, setState] = useState<State | null>(null);
  const [error, setError] = useState("");
  const [tab, setTab] = useState<"edit" | "export" | "markers">("edit");
  const [format, setFormat] = useState("wav");
  const [bitrate, setBitrate] = useState(192);
  const [sampleRate, setSampleRate] = useState(44100);
  const [channels, setChannels] = useState(2);
  const [bitDepth, setBitDepth] = useState(16);
  const [selectionOnly, setSelectionOnly] = useState(false);
  const [recording, setRecording] = useState(false);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const openRef = useRef<HTMLInputElement>(null);
  const convertRef = useRef<HTMLInputElement>(null);
  const audioRef = useRef<HTMLAudioElement>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const dragStart = useRef<number | null>(null);
  const theme = useTheme();

  const refresh = useCallback(async () => {
    const response = await fetch("/api/state");
    if (!response.ok) throw new Error(await readError(response));
    setState(await response.json());
  }, []);

  useEffect(() => {
    refresh().catch((err) => setError(String(err.message || err)));
  }, [refresh]);

  const act = useCallback(async (payload: Record<string, unknown>) => {
    setError("");
    const response = await fetch("/api/action", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!response.ok) {
      setError(await readError(response));
      return;
    }
    setState(await response.json());
  }, []);

  const upload = useCallback(async (files: FileList | File[], mode = "replace") => {
    const body = new FormData();
    Array.from(files).forEach((file) => body.append("file", file));
    body.append("mode", mode);
    const response = await fetch("/api/open", { method: "POST", body });
    if (!response.ok) {
      setError(await readError(response));
      return;
    }
    setState(await response.json());
  }, []);

  const download = useCallback(async (url: string, fallback: string) => {
    const response = await fetch(url);
    if (!response.ok) {
      setError(await readError(response));
      return;
    }
    const blob = await response.blob();
    const name = response.headers.get("Content-Disposition")?.split("filename=")[1]?.replaceAll('"', "") || fallback;
    const href = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = href;
    link.download = name;
    link.click();
    URL.revokeObjectURL(href);
  }, []);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !state?.has_audio) return;
    let cancelled = false;
    fetch(`/api/peaks?buckets=1200&v=${state.revision}`)
      .then((response) => response.json())
      .then((data) => {
        if (cancelled) return;
        const peaks: number[] = data.peaks || [];
        const width = canvas.clientWidth || 800;
        const height = canvas.clientHeight || 220;
        canvas.width = width;
        canvas.height = height;
        const ctx = canvas.getContext("2d");
        if (!ctx) return;
        ctx.fillStyle = theme === "light" ? "#ffffff" : "#181b24";
        ctx.fillRect(0, 0, width, height);
        if (state.selection) {
          ctx.fillStyle = theme === "light" ? "#edf1ff" : "#243056";
          const x1 = (state.selection.start / state.duration) * width;
          const x2 = (state.selection.end / state.duration) * width;
          ctx.fillRect(x1, 0, Math.max(1, x2 - x1), height);
        }
        ctx.strokeStyle = theme === "light" ? "#3b5bdb" : "#7b93ff";
        ctx.beginPath();
        peaks.forEach((peak, index) => {
          const x = (index / Math.max(1, peaks.length - 1)) * width;
          const amp = Math.min(1, peak) * (height / 2 - 8);
          ctx.moveTo(x, height / 2 - amp);
          ctx.lineTo(x, height / 2 + amp);
        });
        ctx.stroke();
        ctx.strokeStyle = "#c92a2a";
        const cursorX = (state.cursor / Math.max(state.duration, 0.001)) * width;
        ctx.beginPath();
        ctx.moveTo(cursorX, 0);
        ctx.lineTo(cursorX, height);
        ctx.stroke();
        state.markers.forEach((marker) => {
          const x = (marker.time / Math.max(state.duration, 0.001)) * width;
          ctx.fillStyle = "#12b886";
          ctx.fillRect(x, 0, 2, height);
        });
      })
      .catch((err) => setError(String(err.message || err)));
    return () => {
      cancelled = true;
    };
  }, [state, theme]);

  const timeAt = (event: MouseEvent<HTMLCanvasElement>) => {
    const canvas = canvasRef.current;
    if (!canvas || !state) return 0;
    const box = canvas.getBoundingClientRect();
    return Math.max(0, Math.min(state.duration, ((event.clientX - box.left) / box.width) * state.duration));
  };

  const toggleRecord = async () => {
    if (recording) {
      recorderRef.current?.stop();
      setRecording(false);
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      chunksRef.current = [];
      recorder.ondataavailable = (event) => {
        if (event.data.size) chunksRef.current.push(event.data);
      };
      recorder.onstop = async () => {
        stream.getTracks().forEach((track) => track.stop());
        const blob = new Blob(chunksRef.current, { type: recorder.mimeType || "audio/webm" });
        const file = new File([blob], "recording.webm", { type: blob.type });
        await upload([file], state?.has_audio ? "append" : "replace");
      };
      recorderRef.current = recorder;
      recorder.start();
      setRecording(true);
    } catch (err) {
      setError(String((err as Error).message || err));
    }
  };

  if (!state) return <div className="app"><p style={{ padding: 24 }}>{error || "Loading raugen-audio-editing…"}</p></div>;

  return (
    <div className="app">
      <header className="header">
        <div className="brand"><span className="mark">A</span> raugen-audio-editing</div>
        <div className="header-end">
          <ThemeToggle />
          <div className="local">Local · this device</div>
        </div>
      </header>
      <div className="toolbar">
        <button className="primary" onClick={() => openRef.current?.click()}>Open</button>
        <button onClick={() => { openRef.current?.setAttribute("data-mode", "insert"); openRef.current?.click(); }}>Insert</button>
        <button onClick={() => { openRef.current?.setAttribute("data-mode", "append"); openRef.current?.click(); }}>Add at end</button>
        <button onClick={toggleRecord}>{recording ? "Stop" : "Record"}</button>
        <button disabled={!state.has_audio} onClick={() => audioRef.current?.play()}>Play</button>
        <button onClick={() => audioRef.current?.pause()}>Pause</button>
        <button disabled={!state.can_undo} onClick={() => act({ op: "undo" })}>Undo</button>
        <button disabled={!state.can_redo} onClick={() => act({ op: "redo" })}>Redo</button>
        <button disabled={!state.selection} onClick={() => act({ op: "trim" })}>Trim</button>
        <button disabled={!state.selection} onClick={() => act({ op: "cut" })}>Cut</button>
        <button disabled={!state.selection} onClick={() => act({ op: "copy" })}>Copy</button>
        <button onClick={() => act({ op: "paste" })}>Paste</button>
        <button disabled={!state.selection} onClick={() => act({ op: "delete" })}>Delete</button>
        <button disabled={!state.has_audio} onClick={() => act({ op: "split" })}>Split</button>
        <button disabled={!state.has_audio} onClick={() => act({ op: "marker" })}>Marker</button>
        <button onClick={() => convertRef.current?.click()}>Convert file</button>
        <button className="primary" disabled={!state.has_audio} onClick={() => download(`/api/export?fmt=${format}&bitrate=${bitrate}&sample_rate=${sampleRate}&channels=${channels}&bit_depth=${bitDepth}&selection=${selectionOnly ? 1 : 0}`, `${state.file_name}.${format === "alac" ? "m4a" : format}`)}>Export</button>
      </div>
      <div className="workspace">
        <main
          className="viewer"
          onDragOver={(event) => event.preventDefault()}
          onDrop={(event) => {
            event.preventDefault();
            if (event.dataTransfer.files.length) upload(event.dataTransfer.files);
          }}
        >
          {state.has_audio ? (
            <>
              <canvas
                ref={canvasRef}
                onMouseDown={(event) => {
                  dragStart.current = timeAt(event);
                }}
                onMouseUp={(event) => {
                  const end = timeAt(event);
                  const start = dragStart.current ?? end;
                  dragStart.current = null;
                  if (Math.abs(end - start) < 0.02) act({ op: "select_at", time: end });
                  else act({ op: "selection", start, end });
                }}
              />
              <audio ref={audioRef} src={`/api/mix.wav?v=${state.revision}`} controls style={{ width: "100%", marginTop: 12 }} />
              <p>{state.tracks.length} track{state.tracks.length === 1 ? "" : "s"} · {state.tracks.reduce((count, track) => count + track.clips.length, 0)} clips</p>
            </>
          ) : (
            <div className="drop">
              <h1>Open audio or video</h1>
              <p>Drop a file here. A video file opens as its audio track.</p>
              <button className="primary" onClick={() => openRef.current?.click()}>Choose file</button>
            </div>
          )}
        </main>
        <aside className="inspector">
          <div className="tabs">
            <button className={tab === "edit" ? "active" : ""} onClick={() => setTab("edit")}>Edit</button>
            <button className={tab === "export" ? "active" : ""} onClick={() => setTab("export")}>Export</button>
            <button className={tab === "markers" ? "active" : ""} onClick={() => setTab("markers")}>Markers</button>
          </div>
          {tab === "edit" ? (
            <>
              <label className="field"><span>Volume (dB)</span>
                <input type="number" value={state.effects.gain_db} onChange={(event) => act({ op: "effects", gain_db: Number(event.target.value), fade_in: state.effects.fade_in, fade_out: state.effects.fade_out })} />
              </label>
              <label className="field"><span>Fade in</span>
                <input type="number" step="0.1" value={state.effects.fade_in} onChange={(event) => act({ op: "effects", gain_db: state.effects.gain_db, fade_in: Number(event.target.value), fade_out: state.effects.fade_out })} />
              </label>
              <label className="field"><span>Fade out</span>
                <input type="number" step="0.1" value={state.effects.fade_out} onChange={(event) => act({ op: "effects", gain_db: state.effects.gain_db, fade_in: state.effects.fade_in, fade_out: Number(event.target.value) })} />
              </label>
              <div className="row">
                <button onClick={() => act({ op: "normalize" })}>Normalize</button>
                <button onClick={() => act({ op: "reset_effects" })}>Reset</button>
                <button onClick={() => act({ op: "reverse" })}>Reverse clip</button>
                <button onClick={() => act({ op: "duplicate_clip" })}>Duplicate clip</button>
                <button onClick={() => act({ op: "clip_selection" })}>Clip selection</button>
                <button onClick={() => act({ op: "silence", seconds: 1 })}>Insert silence</button>
              </div>
              {state.clip ? (
                <label className="field"><span>Clip volume (dB)</span>
                  <input type="number" value={state.clip.gain_db} onChange={(event) => act({ op: "clip", gain_db: Number(event.target.value) })} />
                </label>
              ) : null}
              <div className="row">
                <button onClick={() => act({ op: "effect", kind: "denoise", strength: "medium" })}>Reduce noise</button>
                <button onClick={() => act({ op: "effect", kind: "silence", threshold: -45, min_silence: 1 })}>Shorten pauses</button>
                <button onClick={() => act({ op: "effect", kind: "speed", tempo: 1.1, semitones: 0 })}>Speed 1.1x</button>
                <button onClick={() => act({ op: "effect", kind: "loudness", target: -16 })}>Set loudness</button>
              </div>
              <label className="field"><span>EQ</span>
                <select defaultValue="flat" onChange={(event) => act({ op: "eq_preset", name: event.target.value })}>
                  {state.eq_presets.map((item) => <option key={item}>{item}</option>)}
                </select>
              </label>
              <label className="field"><span>Compressor</span>
                <select defaultValue="off" onChange={(event) => act({ op: "compressor", name: event.target.value })}>
                  {state.compressor_presets.map((item) => <option key={item}>{item}</option>)}
                </select>
              </label>
              <div className="row">
                <button onClick={() => act({ op: "add_track" })}>Add track</button>
                <button onClick={() => act({ op: "mute" })}>Mute</button>
                <button onClick={() => act({ op: "solo" })}>Solo</button>
                <button onClick={() => act({ op: "remove_track" })}>Remove track</button>
              </div>
            </>
          ) : null}
          {tab === "export" ? (
            <>
              <label className="field"><span>Format</span>
                <select value={format} onChange={(event) => setFormat(event.target.value)}>
                  {state.formats.map((item) => <option key={item} value={item}>{state.format_labels[item] || item}</option>)}
                </select>
              </label>
              {state.bitrates[format] ? (
                <label className="field"><span>Bitrate</span>
                  <select value={bitrate} onChange={(event) => setBitrate(Number(event.target.value))}>
                    {state.bitrates[format].map((item) => <option key={item} value={item}>{item}</option>)}
                  </select>
                </label>
              ) : null}
              <label className="field"><span>Sample rate</span>
                <select value={sampleRate} onChange={(event) => setSampleRate(Number(event.target.value))}>
                  {state.sample_rates.map((item) => <option key={item} value={item}>{item}</option>)}
                </select>
              </label>
              <label className="field"><span>Channels</span>
                <select value={channels} onChange={(event) => setChannels(Number(event.target.value))}>
                  <option value={1}>Mono</option>
                  <option value={2}>Stereo</option>
                </select>
              </label>
              {format === "wav" ? (
                <label className="field"><span>WAV bit depth</span>
                  <select value={bitDepth} onChange={(event) => setBitDepth(Number(event.target.value))}>
                    {state.wav_bit_depths.map((item) => <option key={item} value={item}>{item}</option>)}
                  </select>
                </label>
              ) : null}
              <label className="field"><span>Export selection only</span>
                <input type="checkbox" checked={selectionOnly} onChange={(event) => setSelectionOnly(event.target.checked)} />
              </label>
              <button onClick={() => download(`/api/regions?fmt=${format}`, "regions.zip")}>Export regions</button>
            </>
          ) : null}
          {tab === "markers" ? (
            <>
              <div className="row">
                <button onClick={() => act({ op: "marker" })}>Add marker</button>
                <button disabled={!state.selection} onClick={() => act({ op: "region" })}>Region from selection</button>
              </div>
              {state.markers.map((marker) => (
                <button key={marker.id} className="item" onClick={() => act({ op: "cursor", time: marker.time })}>
                  {marker.name} · {marker.time.toFixed(2)}s{marker.end != null ? `–${marker.end.toFixed(2)}s` : ""}
                </button>
              ))}
            </>
          ) : null}
        </aside>
      </div>
      <footer className="status">
        <span>{state.has_audio ? `${state.file_name} · ${state.duration_label} · ${state.sample_rate} Hz · ${state.channels} ch` : "Open a file to begin."}{state.selection ? ` · selection ${state.selection.length.toFixed(2)}s` : ""}</span>
        <span className={error ? "error" : ""}>{error}</span>
      </footer>
      <input
        ref={openRef}
        hidden
        type="file"
        accept=".mp3,.wav,.ogg,.oga,.m4a,.aac,.flac,.opus,.wma,.webm,.aif,.aiff,.caf,.mp4,.m4v,.mov,.mkv,.avi,.wmv,.flv"
        onChange={(event) => {
          const mode = openRef.current?.getAttribute("data-mode") || "replace";
          openRef.current?.setAttribute("data-mode", "replace");
          if (event.target.files) upload(event.target.files, mode);
        }}
      />
      <input ref={convertRef} hidden type="file" onChange={async (event) => {
        const file = event.target.files?.[0];
        if (!file) return;
        const body = new FormData();
        body.append("file", file);
        body.append("fmt", format);
        const response = await fetch("/api/convert", { method: "POST", body });
        if (!response.ok) { setError(await readError(response)); return; }
        const blob = await response.blob();
        const href = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = href;
        link.download = file.name.replace(/\.[^.]+$/, format === "alac" ? ".m4a" : `.${format}`);
        link.click();
        URL.revokeObjectURL(href);
      }} />
    </div>
  );
}
