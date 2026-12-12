const messages = {
  en: {
    title: "ID52Mod — Firmware Builder",
    guide: "Installation guide",
    resources: "Resources",
    heading: "Firmware Builder",
    intro: "Choose your original Icom firmware and an ID52Mod release. Build and save the DAT file right in your browser.",
    stock: "Original firmware",
    vendor: "Download from Icom",
    choose: "Choose a DAT file",
    extract: "Extract the DAT from the Icom ZIP archive.",
    release: "ID52Mod release",
    select: "Select a release",
    preloadMr: "Preload Frequency Packs into empty MR groups (00..10)",
    preloadMrDetail: "Optional (OFF by default). Loads RU LPD/PMR/VHF/UHF/Air channels on first boot only if MR groups 00..10 are empty.",
    build: "Build firmware",
    download: "Download DAT",
    preview: "On-screen preview",
    night: "Night",
    day: "Daylight",
    checking: "Checking firmware…",
    verified: "Verified Icom firmware",
    building: "Building and verifying your DAT…",
    complete: "Firmware verified and ready to download.",
    invalidFile: "Choose the original DAT extracted from the Icom archive.",
    unknownFile: "This DAT does not match an official ID-52A/E source. Download it from Icom and try again.",
    wrongSource: "The selected release requires a different Icom firmware version.",
    invalidPatch: "The release patch failed verification. Reload the page and try again.",
    invalidOutput: "The generated DAT failed verification.",
    patchUnavailable: "Could not load the release patch. Try again.",
    unavailable: "Could not load the release catalog. Reload the page and try again.",
    failed: "Verification failed. Reload the page and try again.",
  },
  ru: {
    title: "ID52Mod — Сборщик прошивки",
    guide: "Установка",
    resources: "Ссылки",
    heading: "Сборщик прошивки",
    intro: "Выберите оригинальную прошивку Icom и выпуск ID52Mod. Соберите и сохраните файл DAT прямо в браузере.",
    stock: "Оригинальная прошивка",
    vendor: "Скачать с сайта Icom",
    choose: "Выберите файл DAT",
    extract: "Извлеките DAT из ZIP-архива Icom.",
    release: "Выпуск ID52Mod",
    select: "Выберите выпуск",
    preloadMr: "Загрузить пакеты частот в пустые папки MR (00..10)",
    preloadMrDetail: "По желанию (выкл. по умолчанию). Загрузит RU каналы (LPD, PMR, УКВ, Авиа…) при первом запуске, только если группы MR 00..10 пусты.",
    build: "Собрать прошивку",
    download: "Скачать DAT",
    preview: "Вид экрана",
    night: "Ночная",
    day: "Дневная",
    checking: "Проверяем прошивку…",
    verified: "Проверена оригинальная прошивка Icom",
    building: "Собираем и проверяем DAT…",
    complete: "Прошивка проверена и готова к скачиванию.",
    invalidFile: "Выберите оригинальный файл DAT из архива Icom.",
    unknownFile: "Этот DAT не совпадает с оригинальной прошивкой ID-52A/E. Скачайте файл с сайта Icom и попробуйте снова.",
    wrongSource: "Для выбранного выпуска нужна другая версия прошивки Icom.",
    invalidPatch: "Патч не прошёл проверку. Обновите страницу и попробуйте снова.",
    invalidOutput: "Собранный DAT не прошёл проверку.",
    patchUnavailable: "Не удалось загрузить патч выпуска. Попробуйте ещё раз.",
    unavailable: "Не удалось загрузить список выпусков. Обновите страницу.",
    failed: "Не удалось завершить проверку. Обновите страницу и попробуйте снова.",
  },
};

const requested = new URLSearchParams(location.search).get("lang");
const language = requested === "ru" || (requested !== "en" && /^ru\b/i.test(navigator.language)) ? "ru" : "en";
const t = messages[language];
const el = id => document.getElementById(id);
document.documentElement.lang = language;
document.title = t.title;
el("resources").setAttribute("aria-label", t.resources);
for (const node of document.querySelectorAll("[data-text]")) node.textContent = t[node.dataset.text];
const otherLanguage = language === "ru" ? "en" : "ru";
el("language").href = "?lang=" + otherLanguage;
el("language").lang = otherLanguage;
el("language").hreflang = otherLanguage;
el("language").textContent = otherLanguage.toUpperCase();
el("language").ariaLabel = language === "ru" ? "English" : "Русский";
if (language === "ru") el("guide").href = "https://github.com/grayhex/ID52Mod/blob/main/README.ru.md#установка";

for (const button of document.querySelectorAll("[data-theme]")) {
  button.addEventListener("click", () => {
    const theme = button.dataset.theme;
    document.querySelector(".display").dataset.palette = theme;
    el("theme-name").textContent = theme === "night" ? "Night Amber" : "Daylight Teal";
    for (const control of document.querySelectorAll("[data-theme]")) {
      control.setAttribute("aria-pressed", control === button);
    }
  });
}

const stock = el("stock");
const select = el("release");
const preloadWrap = el("preload-option");
const preloadMr = el("preload-mr");
const build = el("build");
const download = el("download");
const catalog = fetch("./catalog.json", { redirect: "error" }).then(async response => {
  if (!response.ok) throw new Error("unavailable");
  const data = await response.json();
  if (data.schema !== 1 || !Array.isArray(data.sources) || !Array.isArray(data.releases)) {
    throw new Error("unavailable");
  }
  return data;
});

let releases = [];
let sources = [];
let verifiedSource = null;
let worker = null;
let downloadUrl = null;
let busy = false;

function showStatus(id, message, error = false) {
  const node = el(id);
  node.textContent = message;
  node.dataset.error = error;
  node.hidden = !message;
}

function clearDownload() {
  if (downloadUrl) URL.revokeObjectURL(downloadUrl);
  downloadUrl = null;
  download.hidden = true;
  download.removeAttribute("href");
  showStatus("build-status", "");
}

function selectedRelease() {
  return releases.find(release => release.id === select.value);
}

function syncControls() {
  const release = selectedRelease();
  const hasPreload = Boolean(release?.optionalFeatures?.preloadPacksMr);
  preloadWrap.hidden = !hasPreload;
  if (!hasPreload) preloadMr.checked = false;
  preloadMr.disabled = busy || !hasPreload;
  stock.disabled = busy;
  select.disabled = busy || !releases.length;
  build.disabled = busy || !release || verifiedSource?.sha256 !== release.sourceSha256;
}

function runWorker(data, onMessage, onError) {
  worker?.terminate();
  const active = new Worker(new URL("./worker.js", location.href), { type: "module" });
  worker = active;
  active.onmessage = ({ data: result }) => {
    if (worker !== active) return;
    active.terminate();
    worker = null;
    onMessage(result);
  };
  active.onerror = () => {
    if (worker !== active) return;
    active.terminate();
    worker = null;
    onError();
  };
  active.postMessage(data);
}

async function setSource() {
  worker?.terminate();
  worker = null;
  verifiedSource = null;
  clearDownload();
  const file = stock.files[0];
  el("file-name").textContent = file?.name || t.choose;
  el("file-detail").textContent = file ? `${(file.size / 1048576).toFixed(1)} MiB · DAT` : t.extract;
  showStatus("file-status", file ? t.checking : "");
  syncControls();
  if (!file) return;
  const fail = (error = "failed") => showStatus("file-status", Object.hasOwn(t, error) ? t[error] : t.failed, true);
  try {
    await catalog;
    if (stock.files[0] !== file) return;
    runWorker({ file, sources }, result => {
      if (!result.source) return fail(result.error);
      verifiedSource = result.source;
      const matching = releases.filter(release => release.sourceSha256 === result.source.sha256);
      if (matching.length && !matching.includes(selectedRelease())) select.value = matching[0].id;
      updateCompatibility();
    }, fail);
  } catch (error) {
    if (stock.files[0] === file) fail(error.message);
  }
}

function updateCompatibility() {
  const release = selectedRelease();
  const vendor = sources.find(source => source.sha256 === (release?.sourceSha256 ?? verifiedSource?.sha256));
  if (vendor) el("vendor").href = vendor.download;
  if (verifiedSource) {
    const mismatched = release && verifiedSource.sha256 !== release.sourceSha256;
    showStatus("file-status", mismatched ? t.wrongSource : `✓ ${t.verified} ${verifiedSource.version}`, mismatched);
  }
  syncControls();
}

el("file-name").textContent = t.choose;
el("file-detail").textContent = t.extract;
stock.addEventListener("change", setSource);
catalog.then(data => {
  sources = data.sources;
  releases = data.enabled === true ? data.releases : [];
  for (const release of releases) {
    select.add(new Option(release.label, release.id));
  }
  syncControls();
}).catch(() => showStatus("build-status", t.unavailable, true));

select.addEventListener("change", () => {
  clearDownload();
  updateCompatibility();
});
preloadMr.addEventListener("change", () => {
  clearDownload();
});

el("builder").addEventListener("submit", event => {
  event.preventDefault();
  const release = selectedRelease();
  if (build.disabled || !release || verifiedSource?.sha256 !== release.sourceSha256) return;
  clearDownload();
  busy = true;
  syncControls();
  showStatus("build-status", t.building);
  const finish = result => {
    if (result.output) {
      downloadUrl = URL.createObjectURL(new Blob([result.output], { type: "application/octet-stream" }));
      download.href = downloadUrl;
      download.download = release.outputName;
      download.hidden = false;
      showStatus("build-status", t.complete);
    } else {
      showStatus("build-status", Object.hasOwn(t, result.error) ? t[result.error] : t.failed, true);
    }
    busy = false;
    syncControls();
  };
  try {
    const options = { preloadPacksMr: Boolean(!preloadWrap.hidden && preloadMr.checked) };
    runWorker({ file: stock.files[0], sources, release, options }, finish, () => finish({ error: "failed" }));
  } catch {
    finish({ error: "failed" });
  }
});
