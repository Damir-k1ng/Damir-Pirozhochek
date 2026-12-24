import { CINEMATIC_STORY_ID, MONTH_RECAP_ID } from "./cinemaTemplates.js";

const ru = {
  templates: {
    [MONTH_RECAP_ID]: ["Итоги месяца", "Четыре кадра встают по долям, титр меняет шрифты, дальше вспышки, шторка объектива и полосы. 17,5 секунды."],
    [CINEMATIC_STORY_ID]: ["Киноистория", "Быстрая нарезка с наездами под титр, пауза в темноте и спокойные планы. 18,8 секунды."],
  },
  effects: {
    "pz-title": "Анимированный титр", "pz-zoom-punch": "Резкий наезд", "pz-light-burst": "Вспышка с размытием",
    "pz-strobe": "Двойная вспышка", "pz-lens": "Шторка объектива", "pz-iris": "Круглая диафрагма",
  },
  styles: { cover: "Обложка с рукописным словом", flip: "Смена шрифтов", type: "Печать по буквам", tag: "Мелкая подпись", cinema: "Кинотитр" },
  fields: { titleTop: "Верхняя строка", titleMain: "Главное слово", titleNote: "Нижняя строка", titleStyle: "Анимация титра" },
  texts: { top: "Верхняя строка", main: "Главное слово", note: "Подпись", cover: "Слово на обложке" },
  upload: "Загрузить фото и видео", uploadMore: "Добавить ещё", dropHint: "Можно выбрать сразу все файлы или перетащить их сюда",
  counted: (files, slots) => `Файлов: ${files}, мест в шаблоне: ${slots}`,
  repeats: "Файлов меньше, чем мест: часть кадров повторится с другими моментами.",
  extra: (count) => `Не поместилось файлов: ${count}. Их можно поставить вместо других: нажмите на место.`,
  smart: "Умная раскладка", smartHint: "Сильный кадр откроет ролик, из видео возьмётся лучший момент, горизонтальные кадры уйдут в полосы",
  slots: "Места в шаблоне", slot: (number) => `Место ${number}`, seconds: (value) => `${value} с`,
  replace: (number) => `Что поставить на место ${number}`, auto: "Авто", file: "Свой файл",
  titles: "Титры", look: "Фильтр", music: "Музыка", builtIn: "Встроенный бит", silent: "Без музыки", ownMusic: "Своя музыка из аудио или видео",
  musicFailed: "В этом файле не нашлось звука", musicBusy: "Музыка в проекте уже есть, её можно поменять на таймлайне.",
  tempo: "Темп, BPM", length: (value) => `Ролик ${value} с`,
  reading: (done, all) => `Разбираю материалы: ${done} из ${all}`, failed: "Не удалось собрать ролик. Проверьте файлы и попробуйте ещё раз.",
  build: "Собрать ролик", append: "Добавить в конец ролика", demo: "Посмотреть на примере", demoName: "Пример",
  applied: "Ролик собран. Любой кадр, титр и эффект можно поправить на таймлайне.",
  locked: "Покажите и разблокируйте дорожки изображения, наложений и эффектов.", unreadable: (count) => `Не прочитались файлы: ${count}`,
};
const en = {
  templates: {
    [MONTH_RECAP_ID]: ["Month recap", "Four frames land on the beat, the title flips fonts, then flashes, a lens shutter and stacked strips. 17.5 seconds."],
    [CINEMATIC_STORY_ID]: ["Cinematic story", "A fast zoom-punch teaser under the title, a beat of darkness, then calm shots. 18.8 seconds."],
  },
  effects: {
    "pz-title": "Animated title", "pz-zoom-punch": "Zoom punch", "pz-light-burst": "Light burst",
    "pz-strobe": "Double flash", "pz-lens": "Lens shutter", "pz-iris": "Iris close",
  },
  styles: { cover: "Cover with script word", flip: "Font flip", type: "Typewriter", tag: "Small tag", cinema: "Cinema title" },
  fields: { titleTop: "Top line", titleMain: "Main word", titleNote: "Bottom line", titleStyle: "Title animation" },
  texts: { top: "Top line", main: "Main word", note: "Subtitle", cover: "Cover word" },
  upload: "Upload photos and videos", uploadMore: "Add more", dropHint: "Pick all files at once or drop them here",
  counted: (files, slots) => `Files: ${files}, template slots: ${slots}`,
  repeats: "Fewer files than slots: some shots repeat with other moments.",
  extra: (count) => `Files left over: ${count}. Click a slot to use them.`,
  smart: "Smart layout", smartHint: "The strongest frame opens, videos start at their best moment, wide shots go to the strips",
  slots: "Template slots", slot: (number) => `Slot ${number}`, seconds: (value) => `${value} s`,
  replace: (number) => `Media for slot ${number}`, auto: "Auto", file: "Upload",
  titles: "Titles", look: "Filter", music: "Music", builtIn: "Built-in beat", silent: "No music", ownMusic: "Your music from audio or video",
  musicFailed: "No sound found in this file", musicBusy: "The project already has music. Change it on the timeline.",
  tempo: "Tempo, BPM", length: (value) => `Video ${value} s`,
  reading: (done, all) => `Analyzing media: ${done} of ${all}`, failed: "The video could not be built. Check the files and try again.",
  build: "Build video", append: "Append to timeline", demo: "Try with sample media", demoName: "Sample",
  applied: "Video built. Every shot, title and effect is editable on the timeline.",
  locked: "Show and unlock the visuals, overlay and effects tracks.", unreadable: (count) => `Unreadable files: ${count}`,
};

export const cinemaCopy = (language) => (language === "ru" ? ru : en);
export function cinemaTemplateCopy(id, language) {
  const copy = cinemaCopy(language), entry = copy.templates[id];
  return entry ? { title: entry[0], description: entry[1], demo: copy.demo, applied: copy.applied, locked: copy.locked } : null;
}
