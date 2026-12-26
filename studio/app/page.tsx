"use client";

import { useCallback, useEffect, useRef, useState, type MouseEvent } from "react";
import { useTheme } from "./theme";
import {
  MenuBar,
  Header,
  Icon,
  ToolButton,
  ToolGroup,
  RibbonTabs,
  PanelHeading,
  DocumentTab,
  EmptyState,
  ExportMenu,
  ErrorNotice,
} from "./workspace";

const clipCount = (n: number) => (n === 1 ? "1 clip" : n + " clips");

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
  const [playing, setPlaying] = useState(false);
  const [playbackTime, setPlaybackTime] = useState(0);
  const [mixVersion, setMixVersion] = useState(0);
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
    if (
      ![
        "cursor",
        "selection",
        "clear_selection",
        "select_all",
        "select_at",
        "marker",
        "region",
        "copy",
      ].includes(String(payload.op))
    )
      setMixVersion((value) => value + 1);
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
    setMixVersion((value) => value + 1);
    setPlaybackTime(0);
  }, []);

  const download = useCallback(async (url: string, fallback: string) => {
    const response = await fetch(url);
    if (!response.ok) {
      setError(await readError(response));
      return;
    }
    const blob = await response.blob();
    const name =
      response.headers.get("Content-Disposition")?.split("filename=")[1]?.replaceAll('"', "") || fallback;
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
        ctx.fillStyle = theme === "light" ? "#f5f5f5" : "#242927";
        ctx.fillRect(0, 0, width, height);
        ctx.strokeStyle = theme === "light" ? "#dedede" : "#303b35";
        ctx.lineWidth = 1;
        for (let line = 0; line <= 8; line++) {
          const x = (line * width) / 8;
          ctx.beginPath();
          ctx.moveTo(x, 0);
          ctx.lineTo(x, height);
          ctx.stroke();
        }
        for (let line = 1; line < 4; line++) {
          const y = (line * height) / 4;
          ctx.beginPath();
          ctx.moveTo(0, y);
          ctx.lineTo(width, y);
          ctx.stroke();
        }
        if (state.selection) {
          ctx.fillStyle = theme === "light" ? "#cfe4f4" : "#344f51";
          const x1 = (state.selection.start / state.duration) * width;
          const x2 = (state.selection.end / state.duration) * width;
          ctx.fillRect(x1, 0, Math.max(1, x2 - x1), height);
        }
        ctx.strokeStyle = theme === "light" ? "#27855b" : "#8ac6a6";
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

  if (!state)
    return (
      <div className="app audio-app">
        <div className="empty-state">
          <Icon name="audio" size={32} />
          <p>{error || "Opening audio workspace…"}</p>
        </div>
      </div>
    );
  const exportAudio = (fmt = format) =>
    download(
      `/api/export?fmt=${fmt}&bitrate=${bitrate}&sample_rate=${sampleRate}&channels=${channels}&bit_depth=${bitDepth}&selection=${selectionOnly ? 1 : 0}`,
      `${state.file_name}.${fmt === "alac" ? "m4a" : fmt}`,
    );
  const clock = (seconds: number) =>
    `${Math.floor(seconds / 60)
      .toString()
      .padStart(2, "0")}:${(seconds % 60).toFixed(2).padStart(5, "0")}`;

  return (
    <div className="app audio-app">
      <Header
        product="Audio"
        badge="Au"
        documentName={state.has_audio ? state.file_name : "Untitled session"}
      >
        <ToolButton
          icon="open"
          onClick={() => {
            openRef.current?.setAttribute("data-mode", "replace");
            openRef.current?.click();
          }}
        >
          Open
        </ToolButton>
        <ExportMenu
          disabled={!state.has_audio}
          items={[
            { id: "wav", label: "WAV audio", detail: "Uncompressed audio" },
            { id: "mp3", label: "MP3 audio", detail: "Compact, ready to share" },
            { id: "flac", label: "FLAC audio", detail: "Lossless compressed audio" },
          ]}
          onExport={exportAudio}
        />
      </Header>
      <MenuBar
        product="Audio"
        file={[
          {
            label: "Open audio or video…",
            icon: "open",
            onSelect: () => {
              openRef.current?.setAttribute("data-mode", "replace");
              openRef.current?.click();
            },
          },
          {
            label: "Append audio…",
            icon: "plus",
            onSelect: () => {
              openRef.current?.setAttribute("data-mode", "append");
              openRef.current?.click();
            },
          },
          {
            label: "Export audio…",
            icon: "export",
            disabled: !state.has_audio,
            onSelect: () => {
              void exportAudio();
            },
          },
          {
            label: "Close session",
            icon: "close",
            disabled: !state.has_audio,
            onSelect: () => {
              void act({ op: "close" });
            },
          },
        ]}
        edit={[
          {
            label: "Undo",
            icon: "undo",
            disabled: !state.can_undo,
            onSelect: () => {
              void act({ op: "undo" });
            },
          },
          {
            label: "Redo",
            icon: "redo",
            disabled: !state.can_redo,
            onSelect: () => {
              void act({ op: "redo" });
            },
          },
          {
            label: "Cut selection",
            icon: "cut",
            disabled: !state.selection,
            onSelect: () => {
              void act({ op: "cut" });
            },
          },
          {
            label: "Copy selection",
            icon: "copy",
            disabled: !state.selection,
            onSelect: () => {
              void act({ op: "copy" });
            },
          },
          {
            label: "Paste",
            icon: "pages",
            disabled: !state.has_audio,
            onSelect: () => {
              void act({ op: "paste" });
            },
          },
        ]}
      />
      <RibbonTabs
        tabs={[
          { id: "edit", label: "Edit & effects" },
          { id: "markers", label: "Markers & regions" },
          { id: "export", label: "Convert & export" },
        ]}
        value={tab}
        onChange={(value) => setTab(value as typeof tab)}
      >
        <Icon name="headphones" size={13} />
        Audio workspace
      </RibbonTabs>
      <div className="toolbar" aria-label="Audio commands">
        <ToolGroup label="Session">
          <ToolButton
            icon="open"
            onClick={() => {
              openRef.current?.setAttribute("data-mode", "replace");
              openRef.current?.click();
            }}
          >
            Open
          </ToolButton>
          <ToolButton
            icon="plus"
            onClick={() => {
              openRef.current?.setAttribute("data-mode", "insert");
              openRef.current?.click();
            }}
          >
            Insert
          </ToolButton>
          <ToolButton
            icon="audio"
            onClick={() => {
              openRef.current?.setAttribute("data-mode", "append");
              openRef.current?.click();
            }}
          >
            Append
          </ToolButton>
        </ToolGroup>
        <ToolGroup label="History">
          <ToolButton icon="undo" disabled={!state.can_undo} onClick={() => act({ op: "undo" })}>
            Undo
          </ToolButton>
          <ToolButton icon="redo" disabled={!state.can_redo} onClick={() => act({ op: "redo" })}>
            Redo
          </ToolButton>
        </ToolGroup>
        {tab === "edit" ? (
          <>
            <ToolGroup label="Clipboard">
              <ToolButton icon="cut" disabled={!state.selection} onClick={() => act({ op: "cut" })}>
                Cut
              </ToolButton>
              <ToolButton icon="copy" disabled={!state.selection} onClick={() => act({ op: "copy" })}>
                Copy
              </ToolButton>
              <ToolButton icon="pages" onClick={() => act({ op: "paste" })}>
                Paste
              </ToolButton>
            </ToolGroup>
            <ToolGroup label="Selection">
              <ToolButton icon="cut" disabled={!state.selection} onClick={() => act({ op: "trim" })}>
                Trim
              </ToolButton>
              <ToolButton icon="trash" disabled={!state.selection} onClick={() => act({ op: "delete" })}>
                Delete
              </ToolButton>
              <ToolButton icon="audio" disabled={!state.has_audio} onClick={() => act({ op: "split" })}>
                Split
              </ToolButton>
            </ToolGroup>
          </>
        ) : tab === "markers" ? (
          <ToolGroup label="Markers & regions">
            <ToolButton icon="marker" disabled={!state.has_audio} onClick={() => act({ op: "marker" })}>
              Add marker
            </ToolButton>
            <ToolButton icon="plus" disabled={!state.selection} onClick={() => act({ op: "region" })}>
              Selection to region
            </ToolButton>
            <ToolButton
              icon="export"
              disabled={!state.markers.length}
              onClick={() => download(`/api/regions?fmt=${format}`, "regions.zip")}
            >
              Export regions
            </ToolButton>
          </ToolGroup>
        ) : (
          <ToolGroup label="Convert & export">
            <ToolButton icon="file" onClick={() => convertRef.current?.click()}>
              Convert file
            </ToolButton>
            <ToolButton icon="export" disabled={!state.has_audio} onClick={() => exportAudio()}>
              Export {format.toUpperCase()}
            </ToolButton>
          </ToolGroup>
        )}
      </div>
      <div className="workspace">
        <nav className="tool-rail" aria-label="Audio tools">
          <ToolButton
            icon="audio"
            aria-label="Edit and effects"
            className={tab === "edit" ? "active" : ""}
            onClick={() => setTab("edit")}
          />
          <ToolButton
            icon="marker"
            aria-label="Markers and regions"
            className={tab === "markers" ? "active" : ""}
            onClick={() => setTab("markers")}
          />
          <span className="rail-separator" />
          <ToolButton
            icon="export"
            aria-label="Export settings"
            className={tab === "export" ? "active" : ""}
            onClick={() => setTab("export")}
          />
        </nav>
        <aside className="side" aria-label="Audio session">
          <PanelHeading count={state.tracks.length}>Tracks</PanelHeading>
          {state.tracks.map((track, index) => (
            <div
              key={track.id}
              className={`audio-track ${track.clips.some((clip) => clip.id === state.selected_clip) ? "selected" : ""}`}
            >
              <div className="track-title">
                <span className="track-number">{index + 1}</span>
                <Icon name="audio" size={14} />
                <span>{track.name}</span>
              </div>
              <div className="track-details">
                <span>{clipCount(track.clips.length)}</span>
                <span>{track.mute ? "Muted" : track.solo ? "Solo" : "In mix"}</span>
              </div>
            </div>
          ))}
          {!state.tracks.length && (
            <div className="panel-empty">
              <Icon name="headphones" size={27} />
              <p>
                Your audio tracks
                <br />
                will appear here.
              </p>
            </div>
          )}
          <PanelHeading>Session information</PanelHeading>
          <div className="session-info">
            <div>
              <span>Sample rate</span>
              <strong>{state.sample_rate.toLocaleString()} Hz</strong>
            </div>
            <div>
              <span>Channels</span>
              <strong>{state.channels === 2 ? "Stereo" : "Mono"}</strong>
            </div>
            <div>
              <span>Duration</span>
              <strong>{state.duration_label}</strong>
            </div>
          </div>
        </aside>
        <main
          className="viewer"
          onDragOver={(event) => event.preventDefault()}
          onDrop={(event) => {
            event.preventDefault();
            if (event.dataTransfer.files.length) upload(event.dataTransfer.files);
          }}
        >
          <DocumentTab
            name={state.has_audio ? state.file_name : "Untitled session"}
            icon="audio"
            detail="Waveform editor"
          />
          <div className="audio-workspace">
            {state.has_audio ? (
              <>
                <div className="time-ruler">
                  {Array.from({ length: 9 }, (_, i) => (
                    <span key={i}>{clock((state.duration * i) / 8)}</span>
                  ))}
                </div>
                <div className="waveform-header">
                  <Icon name="audio" size={14} />
                  <span>Master mix</span>
                  <small>
                    {state.channels} ch · {state.sample_rate} Hz
                  </small>
                </div>
                <div className="waveform">
                  <canvas
                    ref={canvasRef}
                    aria-label="Waveform. Drag to select a range."
                    onPointerDown={(event) => {
                      if (!event.isPrimary || event.button !== 0) return;
                      event.currentTarget.setPointerCapture(event.pointerId);
                      dragStart.current = timeAt(event);
                    }}
                    onLostPointerCapture={(event) => {
                      if (event.isPrimary) dragStart.current = null;
                    }}
                    onPointerUp={(event) => {
                      if (!event.isPrimary || dragStart.current === null) return;
                      const end = timeAt(event);
                      const start = dragStart.current;
                      dragStart.current = null;
                      if (Math.abs(end - start) < 0.02) {
                        act({ op: "select_at", time: end });
                        setPlaybackTime(end);
                        if (audioRef.current) audioRef.current.currentTime = end;
                      } else act({ op: "selection", start, end });
                    }}
                  />
                  <div
                    className="playhead"
                    style={{ left: `${(playbackTime / Math.max(state.duration, 0.001)) * 100}%` }}
                  />
                </div>
                <div className="selection-info">
                  <span>
                    {state.selection
                      ? `Selection ${clock(state.selection.start)} — ${clock(state.selection.end)}`
                      : "Drag across the waveform to select audio"}
                  </span>
                  <span>
                    {state.selection
                      ? `${state.selection.length.toFixed(3)} s`
                      : clipCount(state.tracks.reduce((n, t) => n + t.clips.length, 0))}
                  </span>
                </div>
              </>
            ) : (
              <EmptyState
                icon="audio"
                title="Open audio or video"
                description="Drop a file here or use the microphone below to start recording."
                formats="WAV · MP3 · FLAC · M4A · OGG · Audio & video"
                onOpen={() => openRef.current?.click()}
              />
            )}
          </div>
          <div className="transport">
            <div className="transport-buttons">
              <ToolButton
                icon="play"
                aria-label="Play"
                disabled={!state.has_audio || playing}
                onClick={() => audioRef.current?.play().catch((err) => setError(err.message))}
              />
              <ToolButton
                icon="pause"
                aria-label="Pause"
                disabled={!playing}
                onClick={() => audioRef.current?.pause()}
              />
              <ToolButton
                icon="mic"
                aria-label={recording ? "Stop recording" : "Record from microphone"}
                className={recording ? "recording" : "record-button"}
                onClick={toggleRecord}
              />
            </div>
            <time>{clock(playbackTime)}</time>
            <span className="transport-duration">/ {clock(state.duration)}</span>
            <span className="transport-label">
              {recording ? "Recording…" : playing ? "Playing" : "Stopped"}
            </span>
          </div>
          <audio
            ref={audioRef}
            src={state.has_audio ? `/api/mix.wav?v=${mixVersion}` : undefined}
            preload="metadata"
            onTimeUpdate={() => setPlaybackTime(audioRef.current?.currentTime || 0)}
            onEmptied={() => {
              setPlaying(false);
              setPlaybackTime(0);
            }}
            onPlay={() => setPlaying(true)}
            onPause={() => setPlaying(false)}
            onEnded={() => setPlaying(false)}
            onError={() => {
              if (state.has_audio) setError("Unable to play the current mix. Try exporting it as WAV.");
            }}
          />
        </main>
        <aside className="inspector" aria-label="Audio properties">
          <PanelHeading>
            {tab === "edit" ? "Effects rack" : tab === "export" ? "Export settings" : "Markers & regions"}
          </PanelHeading>
          <div className="panel-body">
            {tab === "edit" ? (
              <>
                <label className="field">
                  <span>Volume (dB)</span>
                  <input
                    type="number"
                    value={state.effects.gain_db}
                    onChange={(event) =>
                      act({
                        op: "effects",
                        gain_db: Number(event.target.value),
                        fade_in: state.effects.fade_in,
                        fade_out: state.effects.fade_out,
                      })
                    }
                  />
                </label>
                <label className="field">
                  <span>Fade in</span>
                  <input
                    type="number"
                    step="0.1"
                    value={state.effects.fade_in}
                    onChange={(event) =>
                      act({
                        op: "effects",
                        gain_db: state.effects.gain_db,
                        fade_in: Number(event.target.value),
                        fade_out: state.effects.fade_out,
                      })
                    }
                  />
                </label>
                <label className="field">
                  <span>Fade out</span>
                  <input
                    type="number"
                    step="0.1"
                    value={state.effects.fade_out}
                    onChange={(event) =>
                      act({
                        op: "effects",
                        gain_db: state.effects.gain_db,
                        fade_in: state.effects.fade_in,
                        fade_out: Number(event.target.value),
                      })
                    }
                  />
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
                  <label className="field">
                    <span>Clip volume (dB)</span>
                    <input
                      type="number"
                      value={state.clip.gain_db}
                      onChange={(event) => act({ op: "clip", gain_db: Number(event.target.value) })}
                    />
                  </label>
                ) : null}
                <div className="row">
                  <button onClick={() => act({ op: "effect", kind: "denoise", strength: "medium" })}>
                    Reduce noise
                  </button>
                  <button
                    onClick={() => act({ op: "effect", kind: "silence", threshold: -45, min_silence: 1 })}
                  >
                    Shorten pauses
                  </button>
                  <button onClick={() => act({ op: "effect", kind: "speed", tempo: 1.1, semitones: 0 })}>
                    Speed 1.1x
                  </button>
                  <button onClick={() => act({ op: "effect", kind: "loudness", target: -16 })}>
                    Set loudness
                  </button>
                </div>
                <label className="field">
                  <span>EQ</span>
                  <select
                    defaultValue="flat"
                    onChange={(event) => act({ op: "eq_preset", name: event.target.value })}
                  >
                    {state.eq_presets.map((item) => (
                      <option key={item}>{item}</option>
                    ))}
                  </select>
                </label>
                <label className="field">
                  <span>Compressor</span>
                  <select
                    defaultValue="off"
                    onChange={(event) => act({ op: "compressor", name: event.target.value })}
                  >
                    {state.compressor_presets.map((item) => (
                      <option key={item}>{item}</option>
                    ))}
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
                <label className="field">
                  <span>Format</span>
                  <select value={format} onChange={(event) => setFormat(event.target.value)}>
                    {state.formats.map((item) => (
                      <option key={item} value={item}>
                        {state.format_labels[item] || item}
                      </option>
                    ))}
                  </select>
                </label>
                {state.bitrates[format] ? (
                  <label className="field">
                    <span>Bitrate</span>
                    <select value={bitrate} onChange={(event) => setBitrate(Number(event.target.value))}>
                      {state.bitrates[format].map((item) => (
                        <option key={item} value={item}>
                          {item}
                        </option>
                      ))}
                    </select>
                  </label>
                ) : null}
                <label className="field">
                  <span>Sample rate</span>
                  <select value={sampleRate} onChange={(event) => setSampleRate(Number(event.target.value))}>
                    {state.sample_rates.map((item) => (
                      <option key={item} value={item}>
                        {item}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="field">
                  <span>Channels</span>
                  <select value={channels} onChange={(event) => setChannels(Number(event.target.value))}>
                    <option value={1}>Mono</option>
                    <option value={2}>Stereo</option>
                  </select>
                </label>
                {format === "wav" ? (
                  <label className="field">
                    <span>WAV bit depth</span>
                    <select value={bitDepth} onChange={(event) => setBitDepth(Number(event.target.value))}>
                      {state.wav_bit_depths.map((item) => (
                        <option key={item} value={item}>
                          {item}
                        </option>
                      ))}
                    </select>
                  </label>
                ) : null}
                <label className="field">
                  <span>Export selection only</span>
                  <input
                    type="checkbox"
                    checked={selectionOnly}
                    onChange={(event) => setSelectionOnly(event.target.checked)}
                  />
                </label>
                <button onClick={() => download(`/api/regions?fmt=${format}`, "regions.zip")}>
                  Export regions
                </button>
              </>
            ) : null}
            {tab === "markers" ? (
              <>
                <div className="row">
                  <button onClick={() => act({ op: "marker" })}>Add marker</button>
                  <button disabled={!state.selection} onClick={() => act({ op: "region" })}>
                    Region from selection
                  </button>
                </div>
                {state.markers.map((marker) => (
                  <button
                    key={marker.id}
                    className="item"
                    onClick={() => {
                      if (audioRef.current) audioRef.current.currentTime = marker.time;
                      act({ op: "cursor", time: marker.time });
                    }}
                  >
                    {marker.name} · {marker.time.toFixed(2)}s
                    {marker.end != null ? `–${marker.end.toFixed(2)}s` : ""}
                  </button>
                ))}
              </>
            ) : null}
          </div>
        </aside>
      </div>
      <footer className="status">
        <span>
          {state.has_audio
            ? `${state.file_name} · ${state.duration_label} · ${state.sample_rate} Hz · ${state.channels} ch`
            : "Ready to open or record audio"}
        </span>
        <span>Audio workspace · Local editing</span>
      </footer>
      <ErrorNotice message={error} onDismiss={() => setError("")} />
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
      <input
        ref={convertRef}
        hidden
        type="file"
        onChange={async (event) => {
          const file = event.target.files?.[0];
          if (!file) return;
          const body = new FormData();
          body.append("file", file);
          body.append("fmt", format);
          const response = await fetch("/api/convert", { method: "POST", body });
          if (!response.ok) {
            setError(await readError(response));
            return;
          }
          const blob = await response.blob();
          const href = URL.createObjectURL(blob);
          const link = document.createElement("a");
          link.href = href;
          link.download = file.name.replace(/\.[^.]+$/, format === "alac" ? ".m4a" : `.${format}`);
          link.click();
          URL.revokeObjectURL(href);
        }}
      />
    </div>
  );
}
