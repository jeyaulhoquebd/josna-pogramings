// জোছনা: বুদ্ধিমান সাজেশন (IntelliSense)
//
// * টাইপ করার সময় সাজেশন: কিওয়ার্ড, বিল্ট-ইন, ফাইলের নিজের নাম, মডিউলের জিনিস
//   (ইংরেজিতে `if` বা উচ্চারণে `jodi` লিখলেও `যদি` আসে)
// * প্রসঙ্গ বুঝে পরের শব্দ: `প্রতিটি ফল ` লিখে স্পেস দিলেই `মধ্যে` আসে
// * `(` লিখলে প্যারামিটারের ইঙ্গিত, মাউস রাখলে বাংলায় ব্যাখ্যা
//
// সব হিসাব হয় পাইথনের জোছনা সার্ভারে (josna/complete.py); এখানে শুধু VS Code এর রূপে সাজানো।

"use strict";

const vscode = require("vscode");

const KINDS = {
  keyword: "Keyword",
  function: "Function",
  class: "Class",
  variable: "Variable",
  module: "Module",
  method: "Method",
  property: "Property",
  constant: "Constant",
  snippet: "Snippet",
  field: "Field",
};

function kindOf(name) {
  const key = KINDS[name] || "Text";
  return vscode.CompletionItemKind[key];
}

function markdown(text) {
  if (!text) return undefined;
  const md = new vscode.MarkdownString(text);
  md.supportHtml = false;
  return md;
}

/** সার্ভারের একটি সাজেশনকে VS Code এর CompletionItem এ রূপান্তর */
function toCompletionItem(it) {
  const item = new vscode.CompletionItem(it.label, kindOf(it.kind));
  if (it.detail) item.detail = it.detail;
  if (it.doc) item.documentation = markdown(it.doc);
  if (it.insert !== undefined) {
    item.insertText = it.snippet ? new vscode.SnippetString(it.insert) : it.insert;
  }
  if (it.filter) item.filterText = it.filter;
  item.sortText = `${it.sort || "5"}_${it.label}`;
  if (it.sort === "0") item.preselect = true;
  if (it.call) {
    item.command = { command: "editor.action.triggerParameterHints", title: "প্যারামিটার" };
  }
  if (it.data !== undefined) item.josnaData = it.data;
  return item;
}

function toSignatureHelp(sig) {
  const help = new vscode.SignatureHelp();
  const info = new vscode.SignatureInformation(sig.label, markdown(sig.doc));
  info.parameters = (sig.params || []).map((p) => new vscode.ParameterInformation(p));
  help.signatures = [info];
  help.activeSignature = 0;
  const count = info.parameters.length;
  let active = sig.active || 0;
  if (count && active >= count) {
    // *মানগুলো এর মতো প্যারামিটার শেষের দিকে না থাকলে সীমার মধ্যে রাখো
    const star = (sig.params || []).findIndex((p) => p.startsWith("*") && !p.startsWith("**"));
    active = star >= 0 ? star : count - 1;
  }
  help.activeParameter = active;
  return help;
}

function enabled() {
  return vscode.workspace.getConfiguration("josna").get("intellisense.enabled", true);
}

/**
 * @param {vscode.ExtensionContext} context
 * @param {{request: (payload: object) => Promise<object>}} server
 */
function activateIntellisense(context, server) {
  const selector = { language: "josna" };
  const base = (doc, pos) => ({
    path: doc.isUntitled ? "<জোছনা>" : doc.uri.fsPath,
    source: doc.getText(),
    line: pos.line + 1,
    col: pos.character,
  });
  const ask = async (payload) => {
    try {
      return await server.request(payload);
    } catch (e) {
      return undefined;
    }
  };

  const completion = {
    async provideCompletionItems(doc, pos, token, ctx) {
      if (!enabled()) return undefined;
      const reply = await ask(Object.assign(base(doc, pos), {
        op: "complete",
        trigger: (ctx && ctx.triggerCharacter) || "",
      }));
      if (!reply || token.isCancellationRequested) return undefined;
      const items = (reply.items || []).map(toCompletionItem);
      return new vscode.CompletionList(items, !!reply.incomplete);
    },
    async resolveCompletionItem(item, token) {
      if (item.josnaData === undefined || item.documentation) return item;
      const reply = await ask({ op: "resolve", data: item.josnaData, source: "" });
      if (reply && reply.doc && !token.isCancellationRequested) item.documentation = markdown(reply.doc);
      return item;
    },
  };

  const signature = {
    async provideSignatureHelp(doc, pos, token) {
      if (!enabled()) return undefined;
      const reply = await ask(Object.assign(base(doc, pos), { op: "signature" }));
      if (!reply || !reply.signature || token.isCancellationRequested) return undefined;
      return toSignatureHelp(reply.signature);
    },
  };

  const hover = {
    async provideHover(doc, pos, token) {
      if (!enabled()) return undefined;
      const reply = await ask(Object.assign(base(doc, pos), { op: "hover" }));
      const h = reply && reply.hover;
      if (!h || !h.md || token.isCancellationRequested) return undefined;
      const range = new vscode.Range(pos.line, h.col, pos.line, h.end_col);
      return new vscode.Hover(markdown(h.md), range);
    },
  };

  context.subscriptions.push(
    vscode.languages.registerCompletionItemProvider(selector, completion, ".", " "),
    vscode.languages.registerSignatureHelpProvider(selector, signature, {
      triggerCharacters: ["(", ","],
      retriggerCharacters: [")"],
    }),
    vscode.languages.registerHoverProvider(selector, hover)
  );
  return { completion, signature, hover };
}

module.exports = { activateIntellisense, toCompletionItem, toSignatureHelp };
