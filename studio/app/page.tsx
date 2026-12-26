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
type Track = {
  gain_db: number;
  pan: number;
  eq_preset: string;
  compressor_preset: string;
  id: string;
  name: string;
  mute: boolean;
  solo: boolean;
  clips: Clip[];
};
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

function CommitInput({
  value,
  commit,
  label,
  numeric = false,
}: {
  value: string;
  commit: (value: string) => void;
  label?: string;
  numeric?: boolean;
}) {
  return (
    <input
      aria-label={label}
      type={numeric ? "number" : "text"}
      step={numeric ? "any" : undefined}
      maxLength={128}
      defaultValue={value}
      onKeyDown={(event) => {
        if (event.key === "Escape") event.currentTarget.value = value;
        if (event.key === "Enter" || event.key === "Escape") event.currentTarget.blur();
      }}
      onBlur={(event) => {
        const next = event.target.value.trim();
        event.target.value = value;
        if (next && next !== value) commit(next);
      }}
    />
  );
}

function ClipLanes({
  state,
  version,
  act,
}: {
  state: State;
  version: number;
  act: (payload: Record<string, unknown>) => Promise<void>;
}) {
  const [waves, setWaves] = useState<Record<string, number[]>>({});
  const [error, setError] = useState(false);
  const [drag, setDrag] = useState<{ id: string; x: number; at: number; track: string } | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    setError(false);
    fetch("/api/clip-peaks?v=" + version, { signal: controller.signal })
      .then((res) => {
        if (!res.ok) throw Error();
        return res.json();
      })
      .then(setWaves)
      .catch(() => {
        if (!controller.signal.aborted) setError(true);
      });
    return () => controller.abort();
  }, [version]);
  const duration = Math.max(0.001, state.duration);
  return (
    <section aria-label="Clip timeline" className="clip-timeline">
      <div className="clip-instructions">
        {error ? "Could not load clip waveforms." : "Drag clips to move · ← → 10 ms · Shift 100 ms"}
      </div>
      {state.tracks.map((track, i) => {
        const ends: number[] = [];
        const clips = [...track.clips]
          .sort((a, b) => a.at - b.at)
          .map((c) => {
            let row = ends.findIndex((end) => end <= c.at);
            if (row < 0) row = ends.length;
            ends[row] = c.at + c.end - c.start;
            return { c, row };
          });
        return (
          <div
            key={track.id}
            data-lane={track.id}
            className="clip-lane"
            data-target={drag?.track === track.id}
          >
            <div className="lane-name">
              {i + 1} · {track.name} {track.mute ? " · Muted" : ""}
            </div>
            <div className="clip-strip" style={{ height: Math.max(1, ends.length) * 48 }}>
              {clips.map(({ c, row }, j) => {
                const moving = drag?.id === c.id;
                const at = moving ? drag.at : c.at;
                const label = track.name + " clip " + (j + 1) + " at " + at.toFixed(3) + " s";
                const wave = waves[c.id] ?? [];
                const move = (time: number, to = track.id) =>
                  void act({ op: "move_clip", id: c.id, at: Math.max(0, time), track: to });
                return (
                  <button
                    key={c.id}
                    className="timeline-clip"
                    title={label}
                    aria-label={label}
                    aria-pressed={state.selected_clip === c.id}
                    style={{
                      top: row * 48,
                      left: (100 * at) / duration + "%",
                      width: (100 * (c.end - c.start)) / duration + "%",
                    }}
                    onPointerDown={(e) => {
                      if (!e.isPrimary || e.button !== 0) return;
                      e.currentTarget.setPointerCapture(e.pointerId);
                      setDrag({ id: c.id, at: c.at, x: e.clientX, track: track.id });
                    }}
                    onPointerMove={(e) => {
                      if (!moving || !e.currentTarget.hasPointerCapture(e.pointerId)) return;
                      const target =
                        document.elementFromPoint(e.clientX, e.clientY)?.closest<HTMLElement>("[data-lane]")
                          ?.dataset.lane ?? track.id;
                      const delta =
                        ((e.clientX - drag.x) / e.currentTarget.parentElement!.clientWidth) * duration;
                      setDrag({
                        ...drag,
                        at: Math.max(0, Math.min(duration - 0.001, c.at + delta)),
                        track: target,
                      });
                    }}
                    onPointerUp={() => {
                      if (!moving) return;
                      setDrag(null);
                      if (Math.abs(at - c.at) < 0.0001 && drag.track === track.id)
                        void act({ op: "select_clip", id: c.id });
                      else move(at, drag.track);
                    }}
                    onLostPointerCapture={() => setDrag(null)}
                    onClick={(e) => {
                      if (e.detail === 0) void act({ op: "select_clip", id: c.id });
                    }}
                    onKeyDown={(e) => {
                      if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
                        e.preventDefault();
                        e.stopPropagation();
                        move(c.at + (e.shiftKey ? 0.1 : 0.01) * (e.key === "ArrowLeft" ? -1 : 1));
                      }
                    }}
                  >
                    <span>
                      {at.toFixed(3)} s {c.reverse ? " · Reversed" : ""}
                    </span>
                    <svg viewBox="0 -1 256 2" preserveAspectRatio="none" aria-hidden="true">
                      <path
                        d={wave.map((v, k) => "M" + k + " " + -v + "V" + v).join(" ")}
                        stroke="currentColor"
                      />
                    </svg>
                  </button>
                );
              })}
            </div>
          </div>
        );
      })}
    </section>
  );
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
    const next: State = await response.json();
    setState(next);
    if (payload.op === "select_clip") {
      setPlaybackTime(next.cursor);
      if (audioRef.current) audioRef.current.currentTime = next.cursor;
    }
    if (
      ![
        "cursor",
        "selection",
        "clear_selection",
        "select_all",
        "select_at",
        "select_clip",
        "marker",
        "region",
        "select_track",
        "rename_marker",
        "delete_marker",
        "copy",
      ].includes(String(payload.op))
    )
      setMixVersion((value) => value + 1);
  }, []);

  const upload = useCallback(
    async (files: FileList | File[], mode = "replace") => {
      if (!files.length) return;
      if (
        mode === "replace" &&
        state?.has_audio &&
        !window.confirm("Replace this session? Save a project first to keep your edits.")
      )
        return;
      setError("");
      const body = new FormData();
      Array.from(files).forEach((file) => body.append("file", file));
      body.append("mode", mode);
      const response = await fetch("/api/open", { method: "POST", body });
      if (!response.ok) {
        setError(await readError(response));
        return;
      }
      const loaded: State = await response.json();
      setState(loaded);
      setPlaybackTime(loaded.cursor);
      setSampleRate(loaded.sample_rate);
      setChannels(loaded.channels);
      setSelectionOnly(false);
      setMixVersion((value) => value + 1);
    },
    [state?.has_audio],
  );

  const download = useCallback(async (url: string, fallback: string) => {
    setError("");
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
          if (marker.end != null) {
            const end = (marker.end / Math.max(state.duration, 0.001)) * width;
            ctx.fillRect(end - 2, 0, 2, height);
            ctx.fillRect(x, 0, end - x, 3);
          }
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

  const openFile = useCallback((mode = "replace") => {
    if (!openRef.current) return;
    openRef.current.dataset.mode = mode;
    openRef.current.click();
  }, []);
  const saveProject = useCallback(() => {
    if (state?.has_audio)
      void download("/api/project", state.file_name + ".raugen-audio").catch((err) => setError(err.message));
  }, [state, download]);

  useEffect(() => {
    const key = (event: KeyboardEvent) => {
      if (!(event.ctrlKey || event.metaKey) || event.altKey || event.shiftKey) return;
      const command = event.key.toLowerCase();
      if (command !== "s" && command !== "o") return;
      event.preventDefault();
      if (event.repeat) return;
      if (command === "s") saveProject();
      else openFile();
    };
    document.addEventListener("keydown", key);
    return () => document.removeEventListener("keydown", key);
  }, [openFile, saveProject]);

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
  const active =
    state.tracks.find((track) => track.clips.some((clip) => clip.id === state.selected_clip)) ??
    state.tracks[0];
  const hasRegions = state.markers.some((marker) => marker.end != null);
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
        <ToolButton icon="open" onClick={() => openFile("replace")}>
          Open
        </ToolButton>
        <ToolButton
          icon="save"
          disabled={!state.has_audio}
          onClick={saveProject}
          title="Save editable project (Ctrl/⌘ S)"
        >
          Save project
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
            label: "Open media or project…",
            shortcut: "Ctrl O",
            icon: "open",
            onSelect: () => openFile("replace"),
          },
          {
            label: "Save project",
            icon: "save",
            shortcut: "Ctrl S",
            disabled: !state.has_audio,
            onSelect: saveProject,
          },
          {
            label: "Open as new track…",
            icon: "audio",
            onSelect: () => openFile("track"),
          },
          {
            label: "Append audio…",
            icon: "plus",
            onSelect: () => openFile("append"),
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
              if (window.confirm("Close this session? Save a project first to keep your edits."))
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
          <ToolButton icon="open" onClick={() => openFile("replace")}>
            Open
          </ToolButton>
          <ToolButton icon="plus" onClick={() => openFile("insert")}>
            Insert
          </ToolButton>
          <ToolButton icon="audio" onClick={() => openFile("append")}>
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
              disabled={!hasRegions}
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
          <ToolButton icon="plus" className="import-track" onClick={() => openFile("track")}>
            Import track
          </ToolButton>
          {state.tracks.map((track, index) => (
            <button
              type="button"
              aria-pressed={active?.id === track.id}
              disabled={!track.clips.length}
              onClick={() => act({ op: "select_track", id: track.id })}
              key={track.id}
              className={`audio-track ${active?.id === track.id ? "selected" : ""}`}
            >
              <span className="track-title">
                <span className="track-number">{index + 1}</span>
                <Icon name="audio" size={14} />
                <span>{track.name}</span>
              </span>
              <span className="track-details">
                <span>{clipCount(track.clips.length)}</span>
                <span>{track.mute ? "Muted" : track.solo ? "Solo" : "In mix"}</span>
              </span>
            </button>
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
                <ClipLanes state={state} version={mixVersion} act={act} />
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
                title="Open media or a project"
                description="Drop a file here or use the microphone below to start recording."
                formats="WAV · MP3 · FLAC · M4A · OGG · Audio & video"
                onOpen={() => openFile()}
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
            onLoadedMetadata={(event) => {
              event.currentTarget.currentTime = Math.min(state.cursor, state.duration);
            }}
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
          <div className={tab === "edit" ? "panel-body effects-rack" : "panel-body"}>
            {tab === "edit" ? (
              <>
                {active && (
                  <>
                    <label className="field">
                      <span>Active track</span>
                      <select
                        value={active.id}
                        onChange={(event) => act({ op: "select_track", id: event.target.value })}
                      >
                        {state.tracks.map((t) => (
                          <option key={t.id} value={t.id} disabled={!t.clips.length}>
                            {t.name}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label className="field">
                      <span>Track name</span>
                      <CommitInput
                        key={active.id + ":" + active.name}
                        value={active.name}
                        commit={(name) => act({ op: "track", name })}
                      />
                    </label>
                    <label className="field">
                      <span>Track gain (dB)</span>
                      <CommitInput
                        numeric
                        key={active.id + ":" + active.gain_db}
                        value={String(active.gain_db)}
                        commit={(value) => act({ op: "track", gain_db: Number(value) })}
                      />
                    </label>
                    {state.channels === 2 && (
                      <label className="field">
                        <span>Pan (−1 to 1)</span>
                        <CommitInput
                          numeric
                          key={active.id + ":" + active.pan}
                          value={String(active.pan)}
                          commit={(value) => act({ op: "track", pan: Number(value) })}
                        />
                      </label>
                    )}
                    <label className="field">
                      <span>EQ</span>
                      <select
                        value={active?.eq_preset ?? "flat"}
                        onChange={(event) => act({ op: "eq_preset", name: event.target.value })}
                      >
                        {active?.eq_preset === "custom" && (
                          <option disabled value="custom">
                            Custom
                          </option>
                        )}
                        {state.eq_presets.map((item) => (
                          <option key={item}>{item}</option>
                        ))}
                      </select>
                    </label>
                    <label className="field">
                      <span>Compressor</span>
                      <select
                        value={active?.compressor_preset ?? "off"}
                        onChange={(event) => act({ op: "compressor", name: event.target.value })}
                      >
                        {active?.compressor_preset === "custom" && (
                          <option disabled value="custom">
                            Custom
                          </option>
                        )}
                        {state.compressor_presets.map((item) => (
                          <option key={item}>{item}</option>
                        ))}
                      </select>
                    </label>
                    <div className="row track-actions">
                      <button aria-pressed={active.mute} onClick={() => act({ op: "mute" })}>
                        Mute
                      </button>
                      <button aria-pressed={active.solo} onClick={() => act({ op: "solo" })}>
                        Solo
                      </button>
                      <button disabled={state.tracks.length < 2} onClick={() => act({ op: "remove_track" })}>
                        Remove track
                      </button>
                    </div>
                  </>
                )}
                <label className="field">
                  <span>Master gain (dB)</span>
                  <CommitInput
                    numeric
                    key={state.effects.gain_db}
                    value={String(state.effects.gain_db)}
                    commit={(value) => act({ op: "effects", ...state.effects, gain_db: Number(value) })}
                  />
                </label>
                <label className="field">
                  <span>Fade in</span>
                  <CommitInput
                    numeric
                    key={state.effects.fade_in}
                    value={String(state.effects.fade_in)}
                    commit={(value) => act({ op: "effects", ...state.effects, fade_in: Number(value) })}
                  />
                </label>
                <label className="field">
                  <span>Fade out</span>
                  <CommitInput
                    numeric
                    key={state.effects.fade_out}
                    value={String(state.effects.fade_out)}
                    commit={(value) => act({ op: "effects", ...state.effects, fade_out: Number(value) })}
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
                    <CommitInput
                      numeric
                      key={state.clip.gain_db}
                      value={String(state.clip.gain_db)}
                      commit={(value) => act({ op: "clip", ...state.clip, gain_db: Number(value) })}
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
                    {Array.from(new Set([state.sample_rate, ...state.sample_rates])).map((item) => (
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
                {format === "wav" && (
                  <div className="stem-export">
                    <ToolButton
                      icon="export"
                      disabled={!state.has_audio || (selectionOnly && !state.selection?.length)}
                      onClick={() =>
                        download(
                          `/api/stems?bit_depth=${bitDepth}&sample_rate=${sampleRate}&channels=${channels}&selection=${selectionOnly ? 1 : 0}`,
                          "tracks.zip",
                        )
                      }
                    >
                      Export tracks · ZIP
                    </ToolButton>
                    <p>
                      One aligned WAV per track with clips, including muted tracks. Master gain and fades are
                      excluded.
                    </p>
                  </div>
                )}
                <button
                  disabled={!hasRegions}
                  onClick={() => download(`/api/regions?fmt=${format}`, "regions.zip")}
                >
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
                  <div key={marker.id} className="marker-row">
                    <CommitInput
                      label={`Rename ` + marker.name}
                      key={marker.name}
                      value={marker.name}
                      commit={(name) => act({ op: "rename_marker", id: marker.id, name })}
                    />
                    <ToolButton
                      icon="trash"
                      aria-label={`Delete ` + marker.name}
                      onClick={() => act({ op: "delete_marker", id: marker.id })}
                    />
                    <button
                      className="item"
                      onClick={() => {
                        if (audioRef.current) audioRef.current.currentTime = marker.time;
                        act({ op: "cursor", time: marker.time });
                      }}
                    >
                      <Icon name="marker" size={13} /> {marker.time.toFixed(2)}s
                      {marker.end != null ? `–${marker.end.toFixed(2)}s` : ""}
                    </button>
                  </div>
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
        accept=".raugen-audio,.mp3,.wav,.ogg,.oga,.m4a,.aac,.flac,.opus,.wma,.webm,.aif,.aiff,.caf,.mp4,.m4v,.mov,.mkv,.avi,.wmv,.flv"
        onChange={(event) => {
          const mode = openRef.current?.getAttribute("data-mode") || "replace";
          openRef.current?.setAttribute("data-mode", "replace");
          if (event.target.files)
            void upload(Array.from(event.target.files), mode).catch((err) => setError(err.message));
          event.target.value = "";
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
