const form = document.getElementById("ask-form");
const input = document.getElementById("question");
const chatList = document.getElementById("chat-list");
const template = document.getElementById("message-template");
const chatPanel = document.querySelector(".chat-panel");
const statusPanel = document.querySelector(".status-panel");

const patternsList = document.getElementById("patterns-list");

const quickSubjects = document.getElementById("quick-subjects");
const quickList = document.getElementById("quick-list");

const defaultPatterns = [
  "什么是X",
  "X是什么",
  "什么叫X",
  "X的定义是什么",
  "X是什么意思",
  "解释X",
  "请解释X",
  "解释一下X",
];

const quickState = {
  subjects: [],
  items: {},
  activeSubject: null,
};

function addMessage(role, text) {
  const node = template.content.firstElementChild.cloneNode(true);
  node.classList.add(role);
  node.querySelector(".bubble").textContent = text;
  chatList.appendChild(node);
  chatList.scrollTop = chatList.scrollHeight;
  syncPanelHeights();
}

function syncPanelHeights() {
  if (!chatPanel || !statusPanel) {
    return;
  }
  if (window.matchMedia("(max-width: 960px)").matches) {
    statusPanel.style.height = "";
    return;
  }
  statusPanel.style.height = `${chatPanel.getBoundingClientRect().height}px`;
}

function renderPatterns(patterns = []) {
  patternsList.innerHTML = "";
  for (const pattern of patterns) {
    const li = document.createElement("li");
    li.textContent = pattern;
    patternsList.appendChild(li);
  }
}

function clipText(text, maxLen = 58) {
  if (!text) {
    return "";
  }
  if (text.length <= maxLen) {
    return text;
  }
  return `${text.slice(0, maxLen)}...`;
}

async function askQuestion(question) {
  const response = await fetch("/api/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
  });

  if (!response.ok) {
    throw new Error("服务请求失败");
  }

  return response.json();
}

async function fetchQuickReference() {
  const response = await fetch("/api/quick?max=10");
  if (!response.ok) {
    throw new Error("速查数据加载失败");
  }
  return response.json();
}

function renderQuickSubjects() {
  quickSubjects.innerHTML = "";
  for (const subject of quickState.subjects) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "subject-tab";
    button.textContent = subject;
    if (subject === quickState.activeSubject) {
      button.classList.add("active");
    }
    button.addEventListener("click", () => {
      quickState.activeSubject = subject;
      renderQuickSubjects();
      renderQuickCards();
    });
    quickSubjects.appendChild(button);
  }
}

function renderQuickCards() {
  quickList.innerHTML = "";
  const activeItems = quickState.items[quickState.activeSubject] || [];

  if (activeItems.length === 0) {
    const empty = document.createElement("p");
    empty.className = "quick-def";
    empty.textContent = "暂无该学科知识点。";
    quickList.appendChild(empty);
    return;
  }

  for (const item of activeItems) {
    const card = document.createElement("article");
    card.className = "quick-card";

    const top = document.createElement("div");
    top.className = "quick-card-top";

    const title = document.createElement("h4");
    title.textContent = item.term;

    const askBtn = document.createElement("button");
    askBtn.type = "button";
    askBtn.className = "quick-ask";
    askBtn.textContent = "快速提问";
    askBtn.addEventListener("click", () => {
      const question = `什么是${item.term}？`;
      handleQuestion(question);
    });

    top.appendChild(title);
    top.appendChild(askBtn);

    const def = document.createElement("p");
    def.className = "quick-def";
    def.textContent = clipText(item.definition, 70);

    const points = document.createElement("ul");
    points.className = "quick-points";
    for (const p of item.key_points || []) {
      const li = document.createElement("li");
      li.textContent = p;
      points.appendChild(li);
    }

    card.appendChild(top);
    card.appendChild(def);
    if ((item.key_points || []).length > 0) {
      card.appendChild(points);
    }

    quickList.appendChild(card);
  }
  syncPanelHeights();
}

async function loadQuickReference() {
  quickList.innerHTML = '<p class="quick-def">正在加载速查内容...</p>';
  try {
    const data = await fetchQuickReference();
    quickState.subjects = data.subjects || [];
    quickState.items = data.items || {};
    quickState.activeSubject = quickState.subjects[0] || null;

    renderQuickSubjects();
    renderQuickCards();
  } catch (error) {
    quickSubjects.innerHTML = "";
    quickList.innerHTML = '<p class="quick-def">速查内容加载失败，请刷新重试。</p>';
  }
  syncPanelHeights();
}

async function handleQuestion(question) {
  const clean = question.trim();
  if (!clean) {
    return;
  }

  addMessage("user", clean);
  input.value = "";
  input.focus();

  const button = form.querySelector("button");
  button.disabled = true;

  try {
    const data = await askQuestion(clean);

    renderPatterns(data.supported_patterns || defaultPatterns);
    addMessage("assistant", data.answer);
  } catch (error) {
    addMessage("assistant", "请求失败，请检查服务是否正常运行。");
  } finally {
    button.disabled = false;
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  await handleQuestion(input.value);
});

window.addEventListener("resize", syncPanelHeights);

renderPatterns(defaultPatterns);
loadQuickReference();
addMessage("assistant", "你好，我是专业课智能学习助手。你可以问：什么是链表？");
