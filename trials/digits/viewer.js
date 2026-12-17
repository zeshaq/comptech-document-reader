"use strict";
const byId = id => document.getElementById(id);
const page = JSON.parse(byId("example").textContent);
const src = image => "data:image/png;base64," + image;
const labels = {
  product: ["Document Reader", "ডকুমেন্ট রিডার"],
  offline: ["Offline sample", "অফলাইন নমুনা"],
  title: ["Digit check", "অঙ্ক যাচাই"],
  help: ["Select a boxed code to compare the printed digits with the scripted OCR.",
         "ছাপা অঙ্কের সঙ্গে নমুনা ওসিআর মিলিয়ে দেখতে একটি চিহ্নিত কোড বেছে নিন।"],
  register: ["Book fair register", "বইমেলার তালিকা"],
  page: ["Page 1 of 1", "পৃষ্ঠা ১ / ১"],
  ink: ["Printed detail", "ছাপা অংশ"],
  reading: ["Original OCR", "মূল ওসিআর"],
  suggestion: ["Suggested reading", "প্রস্তাবিত পাঠ"],
  confidence: ["Scripted OCR score", "নমুনা ওসিআর স্কোর"],
  evidence: ["Word evidence and coordinates", "শব্দের তথ্য ও স্থানাঙ্ক"],
  note: ["This example uses simulated scores. The check is designed for clear Noto print. It preserves the original reading and cannot add or remove digits.",
         "এখানে নমুনা স্কোর ব্যবহার করা হয়েছে। এই পদ্ধতি নোটো ফন্টের স্পষ্ট ছাপার জন্য তৈরি। মূল পাঠ অক্ষুণ্ণ থাকে। কোনো অঙ্ক যোগ বা বাদ দেওয়া হয় না।"]
};
const statusText = {
  differs: ["Different", "অমিল"],
  agrees: ["Agrees", "মিল"],
  inconclusive: ["Inconclusive", "অনিশ্চিত"]
};
const notes = {
  value_and_script: [
    ["Value and script differ", "মান ও লিপি আলাদা"],
    ["The third character looks like Bengali ৪. Reading it as English 8 changes the value. Both leading zeroes are preserved.",
     "তৃতীয় অঙ্কটি বাংলা ৪-এর মতো। এটিকে ইংরেজি 8 পড়লে মান বদলে যায়। শুরুর দুটি শূন্যই রাখা হয়েছে।"]
  ],
  script: [
    ["Same value, different script", "একই মান, আলাদা লিপি"],
    ["Both readings give 007. The printed version uses Bengali digits. An ordinary number conversion would lose the leading zeroes.",
     "দুটি পাঠেরই মান 007। ছাপা কোডে বাংলা অঙ্ক আছে। সাধারণ সংখ্যা হিসেবে নিলে শুরুর শূন্য দুটি হারিয়ে যাবে।"]
  ],
  agrees: [
    ["The shapes match", "আকৃতি মিলে গেছে"],
    ["Each printed shape matches the reading, including the mix of Bengali and English digits. Agreement alone cannot establish accuracy.",
     "বাংলা ও ইংরেজি অঙ্কের মিশ্রণসহ প্রতিটি ছাপা অঙ্কের আকৃতি পাঠের সঙ্গে মিলেছে। শুধু এই মিল থেকে নির্ভুলতা নিশ্চিত করা যায় না।"]
  ],
  non_digit: [
    ["A letter in the reading", "পাঠে একটি অক্ষর আছে"],
    ["OCR reports S at position three. The printed shape resembles 5. The original contains a letter, so it has no decimal transcription.",
     "ওসিআরে তৃতীয় স্থানে S এসেছে। ছাপা চিহ্নটি 5-এর মতো। মূল পাঠে অক্ষর থাকায় সেটি দশমিক অঙ্কে লেখা হয়নি।"]
  ],
  ambiguous: [
    ["Letter or digit?", "অক্ষর নাকি অঙ্ক?"],
    ["The stall code contains the letter O. It looks similar to zero, so the comparison leaves it unresolved.",
     "স্টলের কোডে ইংরেজি O অক্ষরটি আছে। দেখতে শূন্যের মতো হওয়ায় তুলনা করে সিদ্ধান্তে পৌঁছানো যায়নি।"]
  ],
  low_contrast: [
    ["Faint print", "ফিকে ছাপা"],
    ["There is too little contrast between the ink and paper for a reliable comparison. The decimal string just transcribes the OCR.",
     "কাগজের তুলনায় কালির রং এতটাই হালকা যে নির্ভরযোগ্যভাবে মেলানো যায়নি। দশমিক অঙ্কগুলো মূল ওসিআর থেকে নেওয়া।"]
  ],
  segmentation: [
    ["Character counts differ", "চিহ্নের সংখ্যায় অমিল"],
    ["Four shapes appear in the box. OCR supplied three characters. The checker cannot add a missing digit or decide where it belongs.",
     "চিহ্নিত অংশে চারটি আকৃতি দেখা যাচ্ছে। ওসিআরে এসেছে তিনটি। এই যাচাইয়ে কোনো অঙ্ক যোগ করা বা তার অবস্থান নির্ধারণ করা যায় না।"]
  ]
};
const buttons = [];
let language = 0;
let selected = 0;

function number(id, text, changes) {
  const node = byId(id);
  node.replaceChildren();
  [...text].forEach((char, i) => {
    const part = document.createElement(changes.includes(i) ? "mark" : "span");
    part.textContent = char;
    node.append(part);
  });
}

function decimal(id, reading) {
  const node = byId(id);
  if (!reading) {
    node.textContent = language ? "অক্ষর আছে" : "Contains a letter";
    return;
  }
  const value = document.createElement("b");
  value.textContent = reading.ascii;
  node.replaceChildren(language ? "দশমিক অঙ্ক  " : "Decimal  ", value);
}

function show(index) {
  selected = (index + page.items.length) % page.items.length;
  const item = page.items[selected];
  const {word, check} = item;
  const candidate = check.candidate;
  const count = n => language ? String(n).replace(/\d/g, s => "০১২৩৪৫৬৭৮৯"[s]) : n;
  buttons.forEach((button, i) => {
    button.setAttribute("aria-pressed", i === selected);
    const row = page.items[i];
    button.setAttribute("aria-label", row.title[language] + " · " + row.word.text + " · " +
      statusText[row.check.status][language]);
  });
  byId("name").textContent = item.title[language];
  byId("counter").textContent = count(selected+1) + " / " + count(page.items.length);
  byId("crop").src = src(item.crop);
  byId("crop").alt = item.title[language] + (language ? " কোডের ছাপা অংশ" : " printed code");
  byId("crop").width = item.size[0] * 3;
  byId("state").dataset.status = check.status;
  byId("state").textContent = statusText[check.status][language];
  number("raw", word.text, check.indices || []);
  number("candidate", candidate ? candidate.text : "—", check.indices || []);
  decimal("rawDecimal", check.observed);
  if (candidate) decimal("nextDecimal", candidate);
  else byId("nextDecimal").textContent = language ? "প্রস্তাব নেই" : "No alternative";
  const note = notes[check.change || check.reason || check.status];
  byId("finding").textContent = note[0][language];
  byId("explanation").textContent = note[1][language];
  byId("score").textContent = String(word.confidence);
  byId("record").textContent = JSON.stringify({method:page.method, word, check}, null, 2);
}

function localise() {
  document.documentElement.lang = language ? "bn" : "en";
  document.title = labels.title[language] + " · Comptech " + labels.product[language];
  for (const [id, pair] of Object.entries(labels)) byId(id).textContent = pair[language];
  byId("document").alt = language ? "মেঘনা পাঠাগারের বইমেলার সাতটি কোড" :
    "Meghna Reading Room book fair register with seven codes";
  byId("language").textContent = language ? "English" : "বাংলা";
  byId("language").lang = language ? "en" : "bn";
  byId("prev").setAttribute("aria-label", language ? "আগের কোড" : "Previous code");
  byId("next").setAttribute("aria-label", language ? "পরের কোড" : "Next code");
  show(selected);
}

byId("document").src = src(page.page);
for (const [i, item] of page.items.entries()) {
  const [l,t,r,b] = item.word.box.bounds;
  const [w,h] = page.size;
  const button = document.createElement("button");
  button.className = "zone";
  button.setAttribute("aria-controls", "inspect");
  Object.assign(button.style, {left:l*100/w+"%", top:t*100/h+"%", width:(r-l)*100/w+"%", height:(b-t)*100/h+"%"});
  button.addEventListener("click", () => {
    show(i);
    if (matchMedia("(max-width:760px)").matches) byId("inspect").scrollIntoView({block:"nearest"});
  });
  byId("document").parentElement.append(button);
  buttons.push(button);
}
byId("language").onclick = () => { language = 1 - language; localise(); };
byId("prev").onclick = () => show(selected - 1);
byId("next").onclick = () => show(selected + 1);
document.addEventListener("keydown", event => {
  if (event.ctrlKey || event.altKey || event.metaKey || event.shiftKey) return;
  if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
  event.preventDefault();
  show(selected + (event.key === "ArrowRight" ? 1 : -1));
  if (buttons.includes(document.activeElement)) buttons[selected].focus();
});
localise();
