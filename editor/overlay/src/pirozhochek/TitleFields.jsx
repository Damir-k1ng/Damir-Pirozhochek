import { cinemaCopy } from "./copy.js";
import { TITLE_FIELDS, TITLE_STYLES } from "./cinemaEffects.js";
import "./cinemaTemplate.css";

export function TitleFields({ clip, language, onChange }) {
  const copy = cinemaCopy(language);
  return (
    <div className="cinema-fields">
      {TITLE_FIELDS.map((key) => (
        <label key={key}><span>{copy.fields[key]}</span>
          <input type="text" maxLength={120} value={clip[key]} onChange={(event) => onChange({ [key]: event.target.value })} />
        </label>
      ))}
      <label><span>{copy.fields.titleStyle}</span>
        <select value={clip.titleStyle} onChange={(event) => onChange({ titleStyle: event.target.value })}>
          {TITLE_STYLES.map((style) => <option key={style} value={style}>{copy.styles[style]}</option>)}
        </select>
      </label>
    </div>
  );
}
