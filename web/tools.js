const classicGrammar = "Vn={E};Vt={id,+,*};P={E->E + E|E * E|id};S=E";
const classicSentence = "id + id * id";

const tabButtons = Array.from(document.querySelectorAll(".tools-tab-btn"));
const panes = Array.from(document.querySelectorAll(".tools-pane"));

const handleForm = document.getElementById("handle-form");
const handleGrammarInput = document.getElementById("handle-grammar");
const handleSentenceInput = document.getElementById("handle-sentence");
const handleDemoBtn = document.getElementById("handle-demo-btn");
const handleTreeBadge = document.getElementById("handle-tree-badge");
const handleTokenBadge = document.getElementById("handle-token-badge");
const handleOutput = document.getElementById("handle-output");

const classifyForm = document.getElementById("classify-form");
const classifyInput = document.getElementById("classify-grammar");
const classifyTypeBadge = document.getElementById("classify-type-badge");
const classifyStatusBadge = document.getElementById("classify-status-badge");
const classifyReason = document.getElementById("classify-reason");
const typeTableRows = Array.from(document.querySelectorAll("#type-table tbody tr"));

const lexerForm = document.getElementById("lexer-form");
const lexerInput = document.getElementById("lexer-input");
const lexerOutput = document.getElementById("lexer-output");

let classifyTimer = null;

function setBadge(element, text, status) {
  element.textContent = text;
  element.classList.remove("neutral", "ok", "fail");
  element.classList.add(status);
}

function switchPane(paneId) {
  tabButtons.forEach((button) => {
    button.classList.toggle("active", button.dataset.pane === paneId);
  });
  panes.forEach((pane) => {
    pane.hidden = pane.id !== paneId;
  });
}

function escapeHtml(text) {
  return String(text)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function renderDerivationList(listElement, steps, productions) {
  listElement.innerHTML = "";
  if (!steps || steps.length === 0) {
    const li = document.createElement("li");
    li.textContent = "(empty)";
    listElement.appendChild(li);
    return;
  }

  steps.forEach((step, index) => {
    const li = document.createElement("li");
    if (index === 0) {
      li.textContent = step;
    } else {
      const production = productions[index - 1] || "";
      li.textContent = `${step}    [${production}]`;
    }
    listElement.appendChild(li);
  });
}

function renderHandleInForm(sententialForm, span) {
  const text = String(sententialForm || "").trim();
  if (!text) return "(empty)";
  const symbols = text.split(/\s+/);
  if (!Array.isArray(span) || span.length !== 2) {
    return escapeHtml(text);
  }

  const start = Number(span[0]);
  const end = Number(span[1]);
  if (!Number.isInteger(start) || !Number.isInteger(end) || start < 0 || end >= symbols.length || start > end) {
    return escapeHtml(text);
  }

  const before = symbols.slice(0, start).map(escapeHtml).join(" ");
  const handle = symbols.slice(start, end + 1).map(escapeHtml).join(" ");
  const after = symbols.slice(end + 1).map(escapeHtml).join(" ");

  const parts = [];
  if (before) parts.push(before);
  parts.push(`<span class="handle">${handle}</span>`);
  if (after) parts.push(after);
  return parts.join(" ");
}

function renderReductionList(listElement, reductions) {
  listElement.innerHTML = "";
  if (!reductions || reductions.length === 0) {
    const li = document.createElement("li");
    li.textContent = "(empty)";
    listElement.appendChild(li);
    return;
  }

  reductions.forEach((item) => {
    const li = document.createElement("li");
    const currentHtml = renderHandleInForm(item.current_form || "", item.handle_span || []);
    const reducedText = escapeHtml(item.reduced_form || "");
    const productionText = escapeHtml(item.production || "");
    li.innerHTML = `${currentHtml}  =>  ${reducedText}    [${productionText}]`;
    listElement.appendChild(li);
  });
}

function renderHandleResult(result) {
  setBadge(handleTreeBadge, `语法树数量：${result.parse_tree_count ?? 0}`, "neutral");
  setBadge(handleTokenBadge, `Tokens：${(result.tokens || []).join(" ") || "-"}`, "neutral");

  handleOutput.innerHTML = "";
  const trees = result.trees || [];
  if (trees.length === 0) {
    handleOutput.innerHTML = '<p class="grammar-empty">该句型未能解析成功。</p>';
    return;
  }

  trees.forEach((tree, index) => {
    const card = document.createElement("article");
    card.className = "grammar-card";

    const title = document.createElement("h3");
    title.className = "grammar-card-title";
    title.textContent = `解析树 #${index + 1}`;
    card.appendChild(title);

    const treeView = document.createElement("pre");
    treeView.className = "tree-view";
    treeView.textContent = tree.tree_indented || "";
    card.appendChild(treeView);

    const columns = document.createElement("div");
    columns.className = "derivation-columns";

    const leftSection = document.createElement("section");
    const leftTitle = document.createElement("h4");
    leftTitle.textContent = "最左推导";
    const leftList = document.createElement("ol");
    leftList.className = "derivation-list";
    renderDerivationList(
      leftList,
      (tree.leftmost && tree.leftmost.steps) || [],
      (tree.leftmost && tree.leftmost.productions) || []
    );
    leftSection.appendChild(leftTitle);
    leftSection.appendChild(leftList);

    const rightSection = document.createElement("section");
    const rightTitle = document.createElement("h4");
    rightTitle.textContent = "最左归约（句柄高亮）";
    const rightList = document.createElement("ol");
    rightList.className = "derivation-list";
    renderReductionList(rightList, tree.reductions || []);
    rightSection.appendChild(rightTitle);
    rightSection.appendChild(rightList);

    columns.appendChild(leftSection);
    columns.appendChild(rightSection);
    card.appendChild(columns);
    handleOutput.appendChild(card);
  });
}

function setHandleError(message) {
  setBadge(handleTreeBadge, "语法树数量：-", "neutral");
  setBadge(handleTokenBadge, "Tokens：-", "neutral");
  handleOutput.innerHTML = `<p class="grammar-empty">${escapeHtml(message)}</p>`;
}

async function callHandleApi(grammar, sentence) {
  const response = await fetch("/api/handle", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ grammar, sentence, max_trees: 5 }),
  });
  const payload = await response.json();
  if (!response.ok) {
    throw new Error(payload.error || "句柄分析失败");
  }
  return payload;
}

function clearTypeHighlight() {
  typeTableRows.forEach((row) => row.classList.remove("active-row"));
}

function highlightTypeRow(typeName) {
  clearTypeHighlight();
  const row = typeTableRows.find((item) => item.dataset.type === typeName);
  if (row) {
    row.classList.add("active-row");
  }
}

function renderClassifyResult(result) {
  const typeName = result.type || "-";
  setBadge(classifyTypeBadge, `判定类型：${typeName}`, "ok");
  setBadge(classifyStatusBadge, "状态：验证完成", "ok");
  classifyReason.textContent = [
    `判定依据：${result.reason || "-"}`,
    "",
    `details:`,
    JSON.stringify(result.details || {}, null, 2),
  ].join("\n");
  highlightTypeRow(typeName);
}

function setClassifyError(message) {
  setBadge(classifyTypeBadge, "判定类型：-", "neutral");
  setBadge(classifyStatusBadge, "状态：验证失败", "fail");
  classifyReason.textContent = String(message || "判定失败");
  clearTypeHighlight();
}

async function callClassifyApi(grammar) {
  const response = await fetch("/api/classify", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ grammar }),
  });
  const payload = await response.json();
  if (!response.ok) {
    throw new Error(payload.error || "文法判定失败");
  }
  return payload;
}

function tokenTypeClass(type) {
  const t = String(type || "").toUpperCase();
  if (t === "KEYWORD") return "keyword";
  if (t === "ID") return "id";
  if (t === "NUMBER") return "number";
  if (t === "OPERATOR") return "operator";
  if (t === "ASSIGN") return "assign";
  if (t === "DELIMITER") return "delimiter";
  return "unknown";
}

function renderLexer(tokens) {
  if (!tokens || tokens.length === 0) {
    lexerOutput.innerHTML = '<p class="grammar-empty">没有识别到Token。</p>';
    return;
  }

  const rowsHtml = tokens
    .map((token, index) => {
      const type = escapeHtml(token.type || "UNKNOWN");
      const typeCls = tokenTypeClass(type);
      const value = escapeHtml(token.value || "");
      const start = Number(token.start ?? -1);
      const end = Number(token.end ?? -1);
      return `
        <tr>
          <td>${index + 1}</td>
          <td><code>${value}</code></td>
          <td><span class="token-type ${typeCls}">${type}</span></td>
          <td>[${start}, ${end})</td>
        </tr>
      `;
    })
    .join("");

  lexerOutput.innerHTML = `
    <table class="token-table">
      <thead>
        <tr>
          <th>#</th>
          <th>词素</th>
          <th>Token 类型</th>
          <th>位置</th>
        </tr>
      </thead>
      <tbody>${rowsHtml}</tbody>
    </table>
  `;
}

function setLexerError(message) {
  lexerOutput.innerHTML = `<p class="grammar-empty">${escapeHtml(message)}</p>`;
}

async function callLexerApi(expression) {
  const response = await fetch("/api/lexer", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ expression }),
  });
  const payload = await response.json();
  if (!response.ok) {
    throw new Error(payload.error || "词法分析失败");
  }
  return payload.tokens || [];
}

handleForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const grammar = handleGrammarInput.value.trim();
  const sentence = handleSentenceInput.value.trim();
  if (!grammar || !sentence) {
    setHandleError("请先输入完整的文法和句子");
    return;
  }
  handleOutput.innerHTML = '<p class="grammar-empty">正在分析...</p>';
  try {
    const result = await callHandleApi(grammar, sentence);
    renderHandleResult(result);
  } catch (error) {
    setHandleError(error.message || "句柄分析失败");
  }
});

handleDemoBtn.addEventListener("click", () => {
  handleGrammarInput.value = classicGrammar;
  handleSentenceInput.value = classicSentence;
});

classifyForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const grammar = classifyInput.value.trim();
  if (!grammar) {
    setClassifyError("请输入文法四元组");
    return;
  }
  classifyReason.textContent = "正在验证...";
  try {
    const result = await callClassifyApi(grammar);
    renderClassifyResult(result);
  } catch (error) {
    setClassifyError(error.message || "文法判定失败");
  }
});

classifyInput.addEventListener("input", () => {
  const grammar = classifyInput.value.trim();
  if (!grammar) {
    setClassifyError("请输入文法四元组");
    return;
  }
  if (classifyTimer) clearTimeout(classifyTimer);
  classifyTimer = setTimeout(async () => {
    try {
      const result = await callClassifyApi(grammar);
      renderClassifyResult(result);
    } catch (error) {
      setClassifyError(error.message || "文法判定失败");
    }
  }, 500);
});

lexerForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const expression = lexerInput.value.trim();
  if (!expression) {
    setLexerError("请输入表达式");
    return;
  }
  lexerOutput.innerHTML = '<p class="grammar-empty">正在词法分析...</p>';
  try {
    const tokens = await callLexerApi(expression);
    renderLexer(tokens);
  } catch (error) {
    setLexerError(error.message || "词法分析失败");
  }
});

tabButtons.forEach((button) => {
  button.addEventListener("click", () => {
    switchPane(button.dataset.pane);
  });
});

handleGrammarInput.value = classicGrammar;
handleSentenceInput.value = classicSentence;
classifyInput.value = classicGrammar;
lexerInput.value = "x = 5 + a * 10";
switchPane("tab-handle");
