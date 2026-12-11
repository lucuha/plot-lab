// All tools use the same local file, drop and sample workflow. No persistence.
(() => {
  "use strict";
  // One record per line. Preserve empty fields and quoted delimiters, e.g.
  // "東京, A",12. Escaped quotes use standard CSV doubled double-quotes.
  function delimiter(line) {
    return line.replace(/"(?:[^"]|"")*"/g, "").match(/[,\t;]/)?.[0];
  }
  function fields(line, separator) {
    if (!separator) return line.trim().split(/\s+/);
    if (!line.includes('"')) return line.split(separator).map(value => value.trim());
    let value = "", quoted = false, closed = false;
    const row = [];
    for (let i = 0; i < line.length; i++) {
      const ch = line[i];
      if (ch === '"') {
        if (quoted && line[i + 1] === '"') { value += '"'; i++; }
        else if (quoted) { quoted = false; closed = true; }
        else if (closed || value.trim()) return [];
        else quoted = true;
      } else if (ch === separator && !quoted) {
        row.push(value.trim());
        value = "";
        closed = false;
      } else if (closed && ch.trim()) return [];
      else value += ch;
    }
    if (quoted) return [];
    row.push(value.trim());
    return row;
  }
  window.PlotInput = { delimiter, fields };

  const input = document.getElementById("dataInput");
  const sample = input.defaultValue;
  const picker = document.getElementById("fileInput");
  const status = document.getElementById("inputStatus");
  let revision = 0;

  function announce(message, warning = false) {
    status.textContent = message;
    status.classList.toggle("input-error", warning);
  }
  function replace(value, source) {
    if (input.value.trim() && input.value !== sample && input.value !== value &&
        !window.confirm("入力中のデータを置き換えますか？")) return;
    input.value = value;
    input.dispatchEvent(new Event("input", { bubbles: true }));
    announce(source);
  }
  async function read(file) {
    const request = ++revision;
    if (file.size > 5 * 1024 * 1024) {
      announce("5 MB 以下のテキストファイルを選んでください。", true);
      return;
    }
    try {
      const bytes = await file.arrayBuffer();
      if (request !== revision) return; // A later edit or import wins.
      let text, encoding = "UTF-8";
      try {
        text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
      } catch {
        encoding = "Shift_JIS";
        text = new TextDecoder("shift_jis", { fatal: true }).decode(bytes);
      }
      if (!text.trim() || text.includes("\0")) throw new Error();
      replace(text, file.name + " ・ " + encoding);
    } catch {
      if (request === revision) announce("読み込めません。UTF-8 または Shift_JIS のテキストを選んでください。", true);
    }
  }
  document.getElementById("openFile").addEventListener("click", () => picker.click());
  picker.addEventListener("change", () => {
    const file = picker.files[0];
    picker.value = "";
    if (file) read(file);
  });
  input.addEventListener("input", () => {
    revision++;
    announce("");
    // Don't export the previous plot while processing a new dataset.
    for (const button of document.querySelectorAll("#exportBtn, #pngBtn, #svgBtn")) button.disabled = true;
  });
  input.addEventListener("dragover", event => event.preventDefault());
  input.addEventListener("drop", event => {
    const file = event.dataTransfer?.files[0];
    if (!file) return;
    event.preventDefault();
    read(file);
  });
  document.getElementById("useExample").addEventListener("click", () => {
    revision++;
    replace(sample, "サンプルデータ");
  });
})();
