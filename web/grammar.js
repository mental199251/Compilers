const form = document.getElementById("grammar-form");
const grammarInput = document.getElementById("grammar-quadruple");
const sentenceInput = document.getElementById("grammar-sentence");
const classicBtn = document.getElementById("classic-btn");

const ambiguousBadge = document.getElementById("ambiguous-badge");
const treeCountBadge = document.getElementById("tree-count-badge");
const tokenBadge = document.getElementById("token-badge");
const resultsRoot = document.getElementById("grammar-results");
const treeCardTemplate = document.getElementById("tree-card-template");

const classicGrammar = "Vn={E};Vt={id,+,*};P={E->E + E|E * E|id};S=E";
const classicSentence = "id + id * id";

function setBadge(element, text, status) {
  element.textContent = text;
  element.classList.remove("neutral", "ok", "fail");
  element.classList.add(status);
}

function renderDerivation(listElement, steps, productions) {
  listElement.innerHTML = "";
  listElement.start = 0;
  if (!steps || steps.length === 0) {
    const li = document.createElement("li");
    li.textContent = "(empty)";
    listElement.appendChild(li);
    return;
  }

  for (let i = 0; i < steps.length; i += 1) {
    const li = document.createElement("li");
    if (i === 0) {
      li.textContent = `${steps[i]}`;
    } else {
      const production = productions[i - 1] || "";
      li.textContent = `${steps[i]}    [${production}]`;
    }
    listElement.appendChild(li);
  }
}

function renderResult(result) {
  const ambiguous = Boolean(result.is_ambiguous);
  setBadge(ambiguousBadge, `二义性：${ambiguous ? "是" : "否"}`, ambiguous ? "fail" : "ok");
  setBadge(treeCountBadge, `语法树数量：${result.parse_tree_count ?? 0}`, "neutral");
  const tokens = (result.tokens || []).join(" ") || "-";
  setBadge(tokenBadge, `Tokens：${tokens}`, "neutral");

  resultsRoot.innerHTML = "";
  const trees = result.trees || [];
  if (trees.length === 0) {
    resultsRoot.innerHTML = '<p class="grammar-empty">该句子无法由该文法推导。</p>';
    return;
  }

  trees.forEach((tree, index) => {
    const card = treeCardTemplate.content.firstElementChild.cloneNode(true);
    card.querySelector(".grammar-card-title").textContent = `语法树 #${index + 1}`;
    card.querySelector(".tree-view").textContent = tree.tree_indented || "";

    renderDerivation(
      card.querySelector(".leftmost-list"),
      (tree.leftmost && tree.leftmost.steps) || [],
      (tree.leftmost && tree.leftmost.productions) || []
    );
    renderDerivation(
      card.querySelector(".rightmost-list"),
      (tree.rightmost && tree.rightmost.steps) || [],
      (tree.rightmost && tree.rightmost.productions) || []
    );

    resultsRoot.appendChild(card);
  });
}

async function fetchClassicDemo() {
  const response = await fetch("/api/grammar/demo");
  if (!response.ok) {
    throw new Error("加载经典示例失败");
  }
  return response.json();
}

async function analyzeGrammar(grammar, sentence) {
  const response = await fetch("/api/grammar/analyze", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ grammar, sentence, max_trees: 8 }),
  });

  const payload = await response.json();
  if (!response.ok) {
    throw new Error(payload.error || "分析失败");
  }
  return payload;
}

function setLoading() {
  resultsRoot.innerHTML = '<p class="grammar-empty">正在分析，请稍候...</p>';
}

function setError(message) {
  setBadge(ambiguousBadge, "二义性：分析失败", "fail");
  setBadge(treeCountBadge, "语法树数量：-", "neutral");
  setBadge(tokenBadge, "Tokens：-", "neutral");
  resultsRoot.innerHTML = `<p class="grammar-empty">${message}</p>`;
}

async function runClassicDemo() {
  grammarInput.value = classicGrammar;
  sentenceInput.value = classicSentence;
  setLoading();
  try {
    const result = await fetchClassicDemo();
    renderResult(result);
  } catch (error) {
    setError(error.message || "加载失败");
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const grammar = grammarInput.value.trim();
  const sentence = sentenceInput.value.trim();

  if (!grammar || !sentence) {
    setError("请先输入完整的文法四元组和句子。");
    return;
  }

  setLoading();
  try {
    const result = await analyzeGrammar(grammar, sentence);
    renderResult(result);
  } catch (error) {
    setError(error.message || "分析失败");
  }
});

classicBtn.addEventListener("click", async () => {
  await runClassicDemo();
});

runClassicDemo();
