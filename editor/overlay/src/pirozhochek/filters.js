// Цветовые фильтры. Кожа держится естественной: сдвиги тона небольшие, проверять на крупном лице.
const filter = (id, nameRu, nameEn, css) => ({ id: `pz-${id}`, name: nameEn, nameEn, nameRu, css });
export const PIROZHOCHEK_FILTERS = [
  filter("london", "Лондон", "London", "sepia(0.26) saturate(1.22) contrast(1.05) brightness(0.96)"),
  filter("cinema", "Кино", "Cinema", "contrast(1.09) saturate(1.06) brightness(0.96)"),
  filter("golden", "Золотой час", "Golden hour", "sepia(0.2) saturate(1.3) brightness(1.04)"),
  filter("emerald", "Изумруд", "Emerald", "hue-rotate(6deg) saturate(0.9) contrast(1.1) brightness(0.95)"),
  filter("dusk", "Сумерки", "Dusk", "hue-rotate(-6deg) saturate(1.1) contrast(1.08) brightness(0.9)"),
  filter("retro", "Ретро", "Retro", "sepia(0.38) saturate(0.95) contrast(0.92) brightness(1.06)"),
  filter("fade", "Выцветшая плёнка", "Faded film", "contrast(0.86) saturate(0.84) brightness(1.08)"),
  filter("street", "Улица", "Street", "contrast(1.2) saturate(0.76) brightness(0.98)"),
  filter("juicy", "Сочный", "Juicy", "saturate(1.42) contrast(1.06)"),
  filter("clean", "Чистый свет", "Clean light", "brightness(1.09) contrast(1.03) saturate(1.04)"),
  filter("silver", "Серебро", "Silver", "grayscale(1) contrast(1.05) brightness(1.08)"),
  filter("bleach", "Засветка", "Bleach", "grayscale(0.8) brightness(1.7) contrast(1.15)"),
];
