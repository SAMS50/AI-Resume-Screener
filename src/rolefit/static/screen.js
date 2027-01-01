const MAX_PDF_BYTES = 5 * 1024 * 1024;

const { sample, weights } = JSON.parse(document.getElementById("page-data").textContent);

const form = document.getElementById("screening-form");
const resumeText = document.getElementById("resume-text");
const resumeFile = document.getElementById("resume-file");
const dropZone = document.getElementById("drop-zone");
const fileName = document.getElementById("file-name");
const filePrompt = document.getElementById("file-prompt");
const jobDescription = document.getElementById("job-description");
const analyzeButton = document.getElementById("analyze-button");
const loading = document.getElementById("loading");
const errorMessage = document.getElementById("error");
const aiConsent = document.getElementById("ai-consent");
const consentDialog = document.getElementById("consent-dialog");
const results = document.getElementById("results");
const placeholder = document.getElementById("results-placeholder");
const placeholderTitle = document.getElementById("placeholder-title");

const AI_FALLBACK_NOTES = {
  daily_limit: "Today's limit for AI feedback has been reached.",
  no_evidence: "No resume passage relates to the job description, so there was nothing for the AI to analyze.",
  rate_limited: "The AI service is busy.",
  unsafe_input: "The text contains instructions aimed at AI tools, so it was not sent.",
  unsupported: "The AI's answer could not be confirmed against the resume, so it is not shown.",
};

const TOPIC_LABELS = { skills: "Skills", project: "Project", experience: "Experience" };

let currentRequest = null;
let hasAcceptedConsent = false;

function resumeSource() {
  return form.elements["resume-source"].value;
}

function updateResumeInput() {
  const usePdf = resumeSource() === "pdf";
  resumeText.hidden = usePdf;
  dropZone.hidden = !usePdf;
  updateFileLabel();
}

function updateFileLabel() {
  const file = resumeFile.files[0];
  fileName.textContent = file ? file.name : "";
  filePrompt.textContent = file
    ? "Drop or click to choose a different file"
    : "Drop a PDF here or click to choose a file";
}

function isFileDrag(event) {
  return event.dataTransfer.types.includes("Files");
}

function handleFileDrop(event) {
  if (!isFileDrag(event)) return;
  dropZone.classList.remove("dragging");
  const file = event.dataTransfer.files[0];
  if (!file) return;
  if (!file.name.toLowerCase().endsWith(".pdf")) {
    showError("Only PDF files can be uploaded.");
    return;
  }
  const selection = new DataTransfer();
  selection.items.add(file);
  resumeFile.files = selection.files;
  showError("");
  updateFileLabel();
}

function showError(message) {
  errorMessage.textContent = message;
  errorMessage.hidden = !message;
}

function showResults(isVisible) {
  results.hidden = !isVisible;
  placeholder.hidden = isVisible;
}

function setLoading(isLoading) {
  analyzeButton.disabled = isLoading;
  analyzeButton.classList.toggle("loading", isLoading);
  placeholder.classList.toggle("loading", isLoading);
  placeholderTitle.textContent = isLoading
    ? "Comparing the two texts"
    : "Your result will appear here";
  loading.textContent = isLoading ? "Analyzing..." : "";
}

function findInputError() {
  if (resumeSource() === "pdf") {
    const file = resumeFile.files[0];
    if (!file) return "Choose a PDF resume to upload.";
    if (file.size > MAX_PDF_BYTES) return "The PDF is larger than the 5 MB limit.";
  } else if (!resumeText.value.trim()) {
    return "Paste the resume text or upload a PDF.";
  }
  if (!jobDescription.value.trim()) return "Paste a job description.";
  return "";
}

function buildRequestBody() {
  const body = new FormData();
  body.append("job_description", jobDescription.value);
  if (resumeSource() === "pdf") {
    body.append("resume_file", resumeFile.files[0]);
  } else {
    body.append("resume_text", resumeText.value);
  }
  if (aiConsent?.checked) body.append("ai_consent", "true");
  return body;
}

function requestAnalysis(signal) {
  const path = aiConsent?.checked ? "/api/analyze/enhanced" : "/api/analyze/evidence";
  return postForm(path, buildRequestBody(), signal);
}

async function postForm(path, body, signal) {
  let response;
  try {
    response = await fetch(path, { method: "POST", body, signal });
  } catch (error) {
    if (error.name === "AbortError") throw error;
    throw new Error("Could not reach the server. Check that it is running and try again.");
  }
  const data = await response.json().catch(() => null);
  if (!response.ok || !data) {
    const detail = data?.detail;
    throw new Error(typeof detail === "string" ? detail : "The analysis failed. Try again.");
  }
  return data;
}

function renderSkills(listId, skills, emptyText) {
  const items = (skills.length ? skills : [emptyText]).map((text, index) => {
    const item = document.createElement("li");
    item.textContent = text;
    item.style.setProperty("--i", index);
    item.classList.toggle("none", skills.length === 0);
    return item;
  });
  document.getElementById(listId).replaceChildren(...items);
}

function renderBreakdown(result) {
  const isHybrid = result.scoring_mode === "hybrid";
  const components = isHybrid
    ? [
        ["Skill coverage", result.skill_coverage, weights.skills],
        ["Text similarity", result.text_similarity, weights.text],
      ]
    : [["Text similarity", result.text_similarity, 100]];

  const rows = components.map(([name, value, weight]) => {
    const row = document.createElement("tr");
    const cells = [
      name,
      `${(100 * value).toFixed(1)}%`,
      `${weight}%`,
      (value * weight).toFixed(1),
    ];
    for (const text of cells) {
      row.insertCell().textContent = text;
    }
    return row;
  });
  document.getElementById("breakdown").replaceChildren(...rows);

  const segments = components.map(([, value, weight]) => {
    const segment = document.createElement("div");
    segment.style.width = `${value * weight}%`;
    return segment;
  });
  document.getElementById("points-bar").replaceChildren(...segments);

  const jobSkillCount = result.matched_skills.length + result.missing_skills.length;
  document.getElementById("mode-note").textContent = isHybrid
    ? `${result.matched_skills.length} of ${jobSkillCount} job skills detected.`
    : "No known skills were recognized in the job description, so only text similarity was used.";
}

function createElement(tag, text) {
  const element = document.createElement(tag);
  element.textContent = text;
  return element;
}

function renderAiAnalysis({ ai_analysis: analysis, fallback_reason: reason }) {
  document.getElementById("source-tag").textContent = analysis ? "NLP + AI" : "NLP";
  document.getElementById("ai-analysis").hidden = !analysis;
  const note = document.getElementById("ai-note");
  note.hidden = !reason;
  if (reason) {
    const cause = AI_FALLBACK_NOTES[reason] ?? "AI feedback is not available right now.";
    note.textContent = `${cause} This result comes from the NLP engine alone.`;
  }
  if (!analysis) return;

  document.getElementById("ai-overview").textContent = analysis.overview;
  const strengths = analysis.strengths.map(({ topic, claim, quote, relevance }) =>
    createFinding(TOPIC_LABELS[topic], claim, relevance, quote));
  const gaps = analysis.gaps.map(({ requirement, suggestion }) =>
    createFinding(requirement, suggestion));
  renderFindings("ai-strengths", strengths);
  renderFindings("ai-gaps", gaps);
  document.getElementById("ai-provider").textContent = analysis.provider;
}

function createFinding(title, text, relevance, quote) {
  const item = createElement("li", "");
  item.append(createElement("strong", title), createElement("p", text));
  if (relevance) item.append(createElement("p", relevance));
  if (quote) item.append(createElement("q", quote));
  return item;
}

function renderFindings(listId, items) {
  const list = document.getElementById(listId);
  list.replaceChildren(...items);
  list.parentElement.hidden = items.length === 0;
}

function renderEvidence(evidence) {
  const items = evidence.map(({ text, matched_skills: skills }) => {
    const item = document.createElement("li");
    item.append(createElement("q", text));
    if (skills.length) {
      const note = createElement("span", `Mentions ${skills.join(", ")}`);
      note.className = "hint";
      item.append(note);
    }
    return item;
  });
  document.getElementById("evidence-list").replaceChildren(...items);
  document.getElementById("evidence-count").textContent = evidence.length;
  const section = document.getElementById("evidence");
  section.hidden = evidence.length === 0;
  section.open = false;
}

function renderResult(result) {
  document.getElementById("score-value").textContent = `${result.match_score}%`;
  document
    .getElementById("score-ring")
    .setAttribute("stroke-dasharray", `${result.match_score} 100`);
  document.getElementById("summary").textContent = result.summary;
  const isHybrid = result.scoring_mode === "hybrid";
  renderSkills("matched-skills", result.matched_skills, isHybrid ? "None" : "Not compared");
  renderSkills("missing-skills", result.missing_skills, isHybrid ? "None" : "Not compared");
  document.getElementById("matched-count").textContent = isHybrid ? result.matched_skills.length : "";
  document.getElementById("missing-count").textContent = isHybrid ? result.missing_skills.length : "";
  renderBreakdown(result);
  renderEvidence(result.evidence);
  renderAiAnalysis(result);
  showResults(true);
  results.focus({ preventScroll: true });
  if (results.getBoundingClientRect().top > window.innerHeight / 2) {
    results.scrollIntoView();
  }
}

async function showAnalysis() {
  const request = new AbortController();
  currentRequest = request;
  setLoading(true);
  try {
    renderResult(await requestAnalysis(request.signal));
  } catch (error) {
    if (error.name !== "AbortError") showError(error.message);
  } finally {
    if (currentRequest === request) setLoading(false);
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  showResults(false);
  const inputError = findInputError();
  showError(inputError);
  if (!inputError) showAnalysis();
});

form.addEventListener("reset", () => {
  currentRequest?.abort();
  currentRequest = null;
  setLoading(false);
  showError("");
  showResults(false);
  setTimeout(updateResumeInput);
});

document.getElementById("sample-button").addEventListener("click", () => {
  const wantsAi = aiConsent?.checked;
  form.reset();
  resumeText.value = sample.resume;
  jobDescription.value = sample.job;
  if (wantsAi) aiConsent.checked = true;
});

if (aiConsent) {
  aiConsent.checked = false;
  aiConsent.addEventListener("change", () => {
    if (!aiConsent.checked || hasAcceptedConsent) return;
    aiConsent.checked = false;
    consentDialog.showModal();
  });
  document.getElementById("consent-link").addEventListener("click", () => {
    consentDialog.showModal();
  });
  document.getElementById("consent-accept").addEventListener("click", () => {
    hasAcceptedConsent = true;
    aiConsent.checked = true;
    consentDialog.close();
  });
  document.getElementById("consent-cancel").addEventListener("click", () => {
    consentDialog.close();
  });
}

for (const option of form.elements["resume-source"]) {
  option.addEventListener("change", () => {
    showError("");
    updateResumeInput();
  });
}

resumeFile.addEventListener("change", () => {
  showError("");
  updateFileLabel();
});

dropZone.addEventListener("dragover", (event) => {
  if (isFileDrag(event)) dropZone.classList.add("dragging");
});
dropZone.addEventListener("dragleave", (event) => {
  if (!dropZone.contains(event.relatedTarget)) dropZone.classList.remove("dragging");
});
dropZone.addEventListener("drop", handleFileDrop);

for (const type of ["dragover", "drop"]) {
  window.addEventListener(type, (event) => {
    if (isFileDrag(event)) event.preventDefault();
  });
}

updateResumeInput();
