/* DFA Lexer page – lexer.js */

const DEMO1 = `int x = 3.14 + a * 10;\nif (x >= 0) return x;`;
const DEMO2 = `float y = 3..14;\nint@ z = 5. + 2;`;

const lexerForm     = document.getElementById("lexer-form");
const lexerInput    = document.getElementById("lexer-input");
const analyzeBtn    = document.getElementById("analyze-btn");
const demo1Btn      = document.getElementById("demo1-btn");
const demo2Btn      = document.getElementById("demo2-btn");

const summaryStrip  = document.getElementById("summary-strip");
const badgeTotal    = document.getElementById("badge-total");
const badgeErrors   = document.getElementById("badge-errors");
const badgeKeywords = document.getElementById("badge-keywords");
const badgeIds      = document.getElementById("badge-ids");
const badgeNums     = document.getElementById("badge-nums");

const sourceHighlight = document.getElementById("source-highlight");
const errorPanel    = document.getElementById("error-panel");
const tokenOutput   = document.getElementById("token-output");

// ─── helpers ────────────────────────────────────────────────────────────────

function escHtml(text) {
  return String(text)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function setBadge(el, text, cls) {
  el.textContent = text;
  el.className = "badge " + cls;
}

// ─── source highlight ────────────────────────────────────────────────────────

function renderSourceHighlight(source, tokens) {
  if (!tokens || tokens.length === 0) {
    sourceHighlight.hidden = true;
    return;
  }

  let html = "";
  let cursor = 0;

  for (const tok of tokens) {
    const s = tok.start;
    const e = tok.end;

    // gap before this token (spaces, newlines)
    if (s > cursor) {
      html += escHtml(source.slice(cursor, s));
    }

    const cls = "hl-" + (tok.type || "UNKNOWN");
    html += `<span class="${cls}" title="${escHtml(tok.type)}">${escHtml(source.slice(s, e))}</span>`;
    cursor = e;
  }

  // trailing text
  if (cursor < source.length) {
    html += escHtml(source.slice(cursor));
  }

  sourceHighlight.innerHTML = html;
  sourceHighlight.hidden = false;
}

// ─── error panel ─────────────────────────────────────────────────────────────

function renderErrors(errors) {
  if (!errors || errors.length === 0) {
    errorPanel.hidden = true;
    return;
  }

  const items = errors
    .map((e, i) => `<div class="error-item">${i + 1}. 位置 [${e.start}, ${e.end}) &nbsp;→&nbsp; <code>${escHtml(e.value)}</code> &nbsp;— ${escHtml(e.error)}</div>`)
    .join("");

  errorPanel.innerHTML = `<div class="error-list"><h4>词法错误（${errors.length} 处）</h4>${items}</div>`;
  errorPanel.hidden = false;
}

// ─── token table ─────────────────────────────────────────────────────────────

function renderTokenTable(tokens) {
  if (!tokens || tokens.length === 0) {
    tokenOutput.innerHTML = '<p class="grammar-empty">没有识别到 Token。</p>';
    return;
  }

  const rows = tokens.map((tok, idx) => {
    const rowCls = tok.type === "ERROR" ? " row-error" : "";
    const errCell = tok.error
      ? `<td style="color:#7a1a1a;font-size:0.82rem">${escHtml(tok.error)}</td>`
      : "<td>—</td>";
    return `<tr class="${rowCls}">
      <td>${idx + 1}</td>
      <td><code>${escHtml(tok.value)}</code></td>
      <td><span class="token-badge ${escHtml(tok.type)}">${escHtml(tok.type)}</span></td>
      <td>[${tok.start},&nbsp;${tok.end})</td>
      ${errCell}
    </tr>`;
  }).join("");

  tokenOutput.innerHTML = `
    <div class="token-table-wrap">
      <table class="token-table">
        <thead>
          <tr>
            <th>#</th>
            <th>词素 (Lexeme)</th>
            <th>Token 类型</th>
            <th>位置</th>
            <th>错误信息</th>
          </tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
    </div>
  `;
}

// ─── summary ──────────────────────────────────────────────────────────────────

function renderSummary(tokens, errorCount) {
  const keywords  = tokens.filter(t => t.type === "KEYWORD").length;
  const ids       = tokens.filter(t => t.type === "ID").length;
  const nums      = tokens.filter(t => t.type === "INT" || t.type === "FLOAT").length;

  setBadge(badgeTotal,    `Token 数：${tokens.length}`, "neutral");
  setBadge(badgeErrors,   `错误数：${errorCount}`,      errorCount > 0 ? "fail" : "ok");
  setBadge(badgeKeywords, `关键字：${keywords}`,         "neutral");
  setBadge(badgeIds,      `标识符：${ids}`,              "neutral");
  setBadge(badgeNums,     `数字常量：${nums}`,           "neutral");

  summaryStrip.hidden = false;
}

// ─── API call ─────────────────────────────────────────────────────────────────

async function runAnalysis(expression) {
  analyzeBtn.disabled = true;
  tokenOutput.innerHTML = '<p class="grammar-empty">正在分析...</p>';
  sourceHighlight.hidden = true;
  errorPanel.hidden = true;
  summaryStrip.hidden = true;

  try {
    const resp = await fetch("/api/dfa_lexer", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ expression }),
    });
    const data = await resp.json();

    if (!resp.ok) {
      tokenOutput.innerHTML = `<p class="grammar-empty">分析失败：${escHtml(data.error || "未知错误")}</p>`;
      return;
    }

    const tokens = data.tokens || [];
    const errors = data.errors || [];

    renderSummary(tokens, errors.length);
    renderSourceHighlight(expression, tokens);
    renderErrors(errors);
    renderTokenTable(tokens);
  } catch (err) {
    tokenOutput.innerHTML = `<p class="grammar-empty">请求失败：${escHtml(err.message)}</p>`;
  } finally {
    analyzeBtn.disabled = false;
  }
}

// ─── events ───────────────────────────────────────────────────────────────────

lexerForm.addEventListener("submit", (e) => {
  e.preventDefault();
  const expr = lexerInput.value;
  if (!expr.trim()) return;
  runAnalysis(expr);
});

demo1Btn.addEventListener("click", () => {
  lexerInput.value = DEMO1;
  runAnalysis(DEMO1);
});

demo2Btn.addEventListener("click", () => {
  lexerInput.value = DEMO2;
  runAnalysis(DEMO2);
});

// Auto-run demo1 on page load
lexerInput.value = DEMO1;
runAnalysis(DEMO1);
