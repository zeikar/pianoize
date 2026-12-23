import { load } from "./roll.js";
import { checkSheet } from "./sheet.js";

const AUDIO = /\.(wav|mp3|m4a|aac|ogg|oga|opus|flac)$/i;
const MIDI = /\.midi?$/i;

// The files the home page plays: an arrangement JSON, its audio and, if it has one, its sheet
// JSON, chosen with a button or dropped anywhere on the page, read in the browser and sent nowhere.
// It draws nothing. A pick replaces the files of the kinds it holds, so new audio keeps the
// arrangement; a file that fails its check replaces nothing, and a sheet that is not a new
// arrangement's is dropped. Once the arrangement and the audio are there, onPick(notes,
// audioFile, sheet) gets them, the sheet or null; fail(message) drops audio that failed later,
// while playing, and dropSheet(sheet, message) that sheet, if it is still held, when it failed
// to load.
export function picker({ form, stage, loaded }, onPick) {
  const input = form.elements.files;
  let json = null;
  let notes = null;
  let sound = null;
  let sheetFile = null;
  let sheet = null; // its JSON, checked against the notes once both are there
  let message = "";

  const show = () => {
    for (const [need, file, none] of [
      ["arrangement", json, "Not chosen yet"],
      ["audio", sound, "Not chosen yet"],
      ["sheet", sheetFile, "Optional"],
    ]) {
      const row = form.querySelector(`[data-need="${need}"]`);
      row.toggleAttribute("data-chosen", Boolean(file));
      row.querySelector("dd").textContent = file ? file.name : none;
    }
    const ready = Boolean(notes && sound);
    form.hidden = ready;
    loaded.hidden = !ready;
    // The song takes the page: style.css puts the introduction away.
    document.body.classList.toggle("studio", ready);
    if (ready) {
      const names = [json, sound, sheetFile].filter(Boolean).map((file) => file.name);
      loaded.querySelector(".names").textContent =
        `${names.slice(0, -1).join(", ")} and ${names.at(-1)}`;
    }
    // Where the user is looking: in the card while a file is missing, beside the files' names
    // once both play.
    form.querySelector(".error").textContent = ready ? "" : message;
    loaded.querySelector(".error").textContent = ready ? message : "";
  };

  const take = async (files) => {
    const problems = [];
    let changed = false;
    let picked = null;
    let renewed = false;
    for (const file of files) {
      if (/\.json$/i.test(file.name) || file.type === "application/json") {
        try {
          const parsed = JSON.parse(await file.text());
          // A sheet is checked against the notes below, once every file of the pick is read.
          if (parsed?.pages !== undefined) picked = [file, parsed];
          else {
            notes = load(parsed);
            json = file;
            changed = renewed = true;
          }
        } catch (e) {
          problems.push(`${file.name}: ${e instanceof SyntaxError ? "not valid JSON" : e.message}`);
        }
      } else if (MIDI.test(file.name) || file.type.includes("midi")) {
        problems.push(
          `${file.name} is the MIDI; pick the JSON pianoize export-arrangement writes from it`,
        );
      } else if (file.type.startsWith("audio/") || AUDIO.test(file.name)) {
        if (await playable(file)) {
          sound = file;
          changed = true;
        } else {
          problems.push(`${file.name}: this browser can't play this audio`);
        }
      } else {
        problems.push(`${file.name} is not an arrangement JSON, a sheet JSON or audio`);
      }
    }
    const kept = keptSheet(sheetFile && [sheetFile, sheet], picked, notes, renewed, problems);
    if ((kept?.[1] ?? null) !== sheet) changed = true;
    [sheetFile, sheet] = kept ?? [null, null];
    message = problems.join("\n");
    show();
    if (changed && notes && sound) onPick(notes, sound, sheet);
  };

  for (const button of document.querySelectorAll(".choose")) {
    button.addEventListener("click", () => input.click());
  }
  input.addEventListener("change", () => {
    take([...input.files]);
    // So picking the same file again is a change too.
    input.value = "";
  });

  // A file dropped anywhere is taken; without this the browser would open it in place of the
  // page. While one is dragged over the page, the picker shows, ready for it.
  const files = (e) => e.dataTransfer?.types.includes("Files");
  document.addEventListener("dragover", (e) => {
    if (!files(e)) return;
    e.preventDefault();
    stage.classList.add("over");
  });
  document.addEventListener("dragleave", (e) => {
    if (!e.relatedTarget) stage.classList.remove("over");
  });
  document.addEventListener("drop", (e) => {
    if (!files(e)) return;
    e.preventDefault();
    stage.classList.remove("over");
    take([...e.dataTransfer.files]);
  });

  show();
  return {
    fail(text) {
      sound = null;
      message = text;
      show();
    },
    dropSheet(which, text) {
      if (which !== sheet) return;
      message = [message, `${sheetFile.name}: ${text}`].filter(Boolean).join("\n");
      [sheetFile, sheet] = [null, null];
      show();
    },
  };
}

// Whether the browser can play the file, found by loading its metadata in a scratch element,
// so audio that can't play never replaces audio that can.
function playable(file) {
  return new Promise((resolve) => {
    const probe = new Audio();
    const url = URL.createObjectURL(file);
    const done = (ok) => {
      URL.revokeObjectURL(url);
      probe.removeAttribute("src");
      resolve(ok);
    };
    probe.addEventListener("loadedmetadata", () => done(true), { once: true });
    probe.addEventListener("error", () => done(false), { once: true });
    probe.preload = "metadata";
    probe.src = url;
  });
}

// The sheet a pick leaves, as [file, json] or null: the one picked, if the arrangement takes it or
// it is to wait for one; else the one held, unless a new arrangement (`renewed`) isn't its own.
// A refusal goes into `problems`, and a refused pick replaces nothing.
export function keptSheet(held, picked, notes, renewed, problems) {
  const fits = ([file, json]) => {
    try {
      checkSheet(json, notes);
      return true;
    } catch (e) {
      problems.push(`${file.name}: ${e.message}`);
      return false;
    }
  };
  if (picked && (!notes || fits(picked))) return picked;
  if (held && notes && renewed && !fits(held)) return null;
  return held;
}
