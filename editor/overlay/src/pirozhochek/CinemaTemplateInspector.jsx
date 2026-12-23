import { useEffect, useMemo, useRef, useState } from "react";
import { Check, FilmStrip, Plus, Sparkle, UploadSimple, X } from "@phosphor-icons/react";
import { FILTER_OPTIONS } from "../config/editor.js";
import { MAX_TEMPLATE_BPM, MIN_TEMPLATE_BPM } from "../lib/beatMontage.js";
import { encodeAudioBufferAsWav, getAudioWaveformPeaks } from "../lib/media.js";
import { getMediaFileKind } from "../lib/mediaCompatibility.js";
import { cinemaCopy } from "./copy.js";
import { analyzeAsset, arrangeShots } from "./mediaAnalysis.js";
import { prepareCinemaTemplate } from "./prepareCinemaTemplate.js";
import "./cinemaTemplate.css";

const MEDIA = "image/*,video/*,.mkv,.mov";
const isReady = (asset) => Boolean(asset.src && !asset.preparing && asset.width > 0 && (asset.type === "image" || asset.duration > 0));
const thumbnailOf = (asset) => {
  const frame = asset?.trackFrames?.[0];
  return asset?.type === "image" ? asset.src : (typeof frame === "string" ? frame : frame?.src) || asset?.thumbnail || "";
};

async function readMusic(file) {
  const context = new AudioContext();
  try {
    const decoded = await context.decodeAudioData(await file.arrayBuffer());
    // Из видео берём только звук, чтобы проект не тащил за собой картинку.
    const blob = getMediaFileKind(file) === "audio" ? file : encodeAudioBufferAsWav(decoded);
    return { blob, name: file.name, duration: decoded.duration, peaks: getAudioWaveformPeaks(decoded.getChannelData(0), decoded.duration) };
  } finally {
    void context.close();
  }
}

export function CinemaTemplateInspector({ template, language, closeLabel, cancelLabel, onClose, draft, setDraft, userAssets, hasMusic, musicLocked, shouldAppend, blocked, onUpload, onApply, trOption }) {
  const copy = cinemaCopy(language);
  const [title, description] = copy.templates[template.id];
  const [analysis, setAnalysis] = useState({});
  const [activeSlot, setActiveSlot] = useState(-1);
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [music, setMusic] = useState(null);
  const job = useRef(null);
  useEffect(() => () => job.current?.abort(), []);

  const media = useMemo(() => userAssets.filter((asset) => asset.type === "image" || asset.type === "video"), [userAssets]);
  const usable = media.filter((asset) => !asset.mediaUnavailable);
  const ready = usable.filter(isReady);
  const pending = ready.filter((asset) => !analysis[asset.id]);
  const nextId = pending[0]?.id;
  useEffect(() => {
    if (!nextId) return undefined;
    const controller = new AbortController();
    const asset = media.find((item) => item.id === nextId);
    analyzeAsset(asset, controller.signal)
      .then((result) => { if (!controller.signal.aborted) setAnalysis((current) => ({ ...current, [asset.id]: result })); })
      .catch(() => {});
    return () => controller.abort();
    // Список меняется при каждом шаге импорта; анализ зависит только от очередного файла.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [nextId]);

  const smart = draft.smart ?? true;
  const items = ready.filter((asset) => analysis[asset.id]).map((asset) => ({ asset, ...analysis[asset.id] }));
  const fixed = Object.fromEntries(template.slots.flatMap((slot, index) => {
    const item = items.find(({ asset }) => asset.id === draft.slots?.[slot]);
    return item ? [[index, item]] : [];
  }));
  const arranged = arrangeShots(template.slotInfo, items, fixed, { smart });
  const shown = new Set(arranged.filter(Boolean).map(({ asset }) => asset.id)).size;
  const waiting = usable.length - items.length;
  const bpm = Number(draft.bpm ?? template.defaultBpm);
  const validBpm = Number.isInteger(bpm) && bpm >= MIN_TEMPLATE_BPM && bpm <= MAX_TEMPLATE_BPM;
  const tempo = validBpm ? template.defaultBpm / bpm : 1;
  const number = (value) => new Intl.NumberFormat(language, { maximumFractionDigits: 1 }).format(value);
  const musicChoice = draft.music ?? "built-in";
  const canAddMusic = !hasMusic && !musicLocked;
  const change = (key, value) => setDraft((current) => ({ ...current, [key]: value }));
  const setSlot = (index, id) => setDraft((current) => ({ ...current, slots: { ...current.slots, [template.slots[index]]: id } }));
  const upload = (files) => onUpload(Array.from(files).filter((file) => ["image", "video"].includes(getMediaFileKind(file))), { insertFirstVisual: false, quiet: true });

  const submit = async () => {
    if (job.current) return;
    const controller = new AbortController();
    job.current = controller;
    setBusy(true);
    setError("");
    try {
      const selected = Object.fromEntries(template.slots.map((slot, index) => [slot, arranged[index]?.asset]));
      const { assets } = await prepareCinemaTemplate(template, selected, { label: copy.demoName, signal: controller.signal });
      if (controller.signal.aborted) return;
      onApply({
        assets, bpm, builtInMusic: canAddMusic && musicChoice === "built-in",
        music: canAddMusic && musicChoice === "own" ? music : null,
        cinema: { texts: draft.texts || {}, filterId: draft.filterId || template.filterId },
      });
    } catch (reason) {
      if (!controller.signal.aborted) {
        console.error("Шаблон не собрался", reason);
        setError(copy.failed);
      }
    } finally {
      if (job.current === controller) {
        job.current = null;
        setBusy(false);
      }
    }
  };
  const pickMusic = async (file) => {
    setError("");
    try {
      setMusic(await readMusic(file));
      change("music", "own");
    } catch {
      setError(copy.musicFailed);
    }
  };
  const activeAsset = activeSlot >= 0 ? arranged[activeSlot]?.asset : null;

  return (
    <aside className="voice-panel template-inspector cinema-inspector" aria-label={title}>
      <header className="template-inspector-heading">
        <h2>{title}</h2>
        <button type="button" aria-label={closeLabel} onClick={onClose}><X size={17} /></button>
      </header>
      <div className="voice-tab-body template-setup">
        <p>{description}</p>
        <label className={`cinema-drop ${dragging ? "is-dragging" : ""}`}
          onDragOver={(event) => { if (event.dataTransfer.types.includes("Files")) { event.preventDefault(); setDragging(true); } }}
          onDragLeave={() => setDragging(false)}
          onDrop={(event) => { event.preventDefault(); event.stopPropagation(); setDragging(false); upload(event.dataTransfer.files); }}>
          <UploadSimple size={20} />
          <strong>{usable.length ? copy.uploadMore : copy.upload}</strong>
          <small>{usable.length ? copy.counted(usable.length, template.slots.length) : copy.dropHint}</small>
          <input type="file" multiple accept={MEDIA} aria-label={copy.upload}
            onChange={(event) => { upload(event.currentTarget.files); event.currentTarget.value = ""; }} />
        </label>
        {waiting > 0 ? <p role="status" className="cinema-status">{copy.reading(items.length, usable.length)}<progress max={usable.length} value={items.length} /></p> : null}
        {media.length > usable.length ? <p role="status">{copy.unreadable(media.length - usable.length)}</p> : null}
        {!waiting && items.length > 0 && items.length < template.slots.length ? <p>{copy.repeats}</p> : null}
        {!waiting && items.length > shown ? <p>{copy.extra(items.length - shown)}</p> : null}
        {items.length ? (
          <label className="cinema-toggle">
            <input type="checkbox" checked={smart} onChange={(event) => change("smart", event.target.checked)} />
            <span><b><Sparkle size={13} weight="fill" /> {copy.smart}</b><small>{copy.smartHint}</small></span>
          </label>
        ) : null}

        <section className="cinema-slots" aria-label={copy.slots}>
          {template.slotInfo.map(({ seconds, shape }, index) => {
            const asset = arranged[index]?.asset, image = thumbnailOf(asset);
            return (
              <button key={template.slots[index]} type="button" className={`${activeSlot === index ? "is-active" : ""} ${fixed[index] ? "is-fixed" : ""}`}
                aria-label={copy.slot(index + 1)} aria-pressed={activeSlot === index} data-shape={shape}
                onClick={() => setActiveSlot(activeSlot === index ? -1 : index)}>
                {image ? <img src={image} alt="" /> : asset ? <FilmStrip size={18} /> : <Plus size={16} />}
                <i>{index + 1}</i><em>{copy.seconds(number(seconds * tempo))}</em>
              </button>
            );
          })}
        </section>
        {activeSlot >= 0 ? (
          <section className="cinema-picker">
            <strong>{copy.replace(activeSlot + 1)}</strong>
            <div>
              <button type="button" className={fixed[activeSlot] ? "" : "is-active"} onClick={() => setSlot(activeSlot, "")}><Sparkle size={16} /><span>{copy.auto}</span></button>
              <label><UploadSimple size={16} /><span>{copy.file}</span>
                <input type="file" accept={MEDIA} aria-label={copy.file} onChange={(event) => {
                  const added = upload(event.currentTarget.files)?.[0];
                  event.currentTarget.value = "";
                  if (added) setSlot(activeSlot, added.id);
                }} />
              </label>
              {items.map(({ asset }) => (
                <button key={asset.id} type="button" title={asset.name} aria-label={asset.name} className={activeAsset?.id === asset.id ? "is-active" : ""} onClick={() => setSlot(activeSlot, asset.id)}>
                  {thumbnailOf(asset) ? <img src={thumbnailOf(asset)} alt="" /> : <FilmStrip size={16} />}
                  {fixed[activeSlot]?.asset.id === asset.id ? <Check size={14} weight="bold" /> : null}
                </button>
              ))}
            </div>
          </section>
        ) : null}

        <fieldset className="cinema-fields">
          <legend>{copy.titles}</legend>
          {template.texts.map(({ key, value }) => (
            <label key={key}><span>{copy.texts[key]}</span>
              <input type="text" maxLength={40} value={draft.texts?.[key] ?? value}
                onChange={(event) => change("texts", { ...draft.texts, [key]: event.target.value })} />
            </label>
          ))}
        </fieldset>
        <div className="cinema-fields">
          <label><span>{copy.look}</span>
            <select value={draft.filterId || template.filterId} onChange={(event) => change("filterId", event.target.value)}>
              {FILTER_OPTIONS.map((option) => <option key={option.id} value={option.id}>{trOption(option.name, option)}</option>)}
            </select>
          </label>
          {hasMusic ? <p>{copy.musicBusy}</p> : musicLocked ? null : <>
            <label><span>{copy.music}</span>
              <select value={musicChoice} onChange={(event) => change("music", event.target.value)}>
                <option value="built-in">{copy.builtIn}</option>
                <option value="none">{copy.silent}</option>
                {music ? <option value="own">{music.name}</option> : null}
              </select>
            </label>
            <label className="template-upload cinema-music"><UploadSimple size={15} /><span>{copy.ownMusic}</span>
              <input type="file" accept="audio/*,video/*,.m4a,.mov" aria-label={copy.ownMusic} onChange={(event) => {
                const file = event.currentTarget.files?.[0];
                event.currentTarget.value = "";
                if (file) void pickMusic(file);
              }} />
            </label>
          </>}
          <label><span>{copy.tempo}</span>
            <input type="number" min={MIN_TEMPLATE_BPM} max={MAX_TEMPLATE_BPM} step="1" value={draft.bpm ?? template.defaultBpm} onChange={(event) => change("bpm", event.target.value)} />
          </label>
          {validBpm ? <output>{copy.length(number(template.getDuration(bpm)))}</output> : null}
        </div>
        {blocked ? <p role="status">{copy.locked}</p> : null}
        {error ? <p role="alert">{error}</p> : null}
      </div>
      <footer className="cinema-actions">
        <button type="button" className="template-apply" disabled={busy || blocked || !validBpm || waiting > 0} onClick={submit}>
          {!items.length ? copy.demo : shouldAppend(items[0].asset) ? copy.append : copy.build}
        </button>
        {busy ? <button type="button" onClick={() => job.current?.abort()}>{cancelLabel}</button> : null}
      </footer>
    </aside>
  );
}
