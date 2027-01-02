// "ঠিক করে দাও": ভুলের দাগের বাল্ব থেকে সাধারণ ভুল ঠিক করা (`python -m josna fix --json --stdin`)।
//
// পাইথন চলে শুধু ব্যবহারকারী চাইলে। কার্সর ভুলের উপর গেলেই VS Code নিজে থেকে জিজ্ঞেস করে; তখন শুধু
// "সমাধান খোঁজো" দেখানো হয়, ধীর কম্পিউটারে যেন বারবার পাইথন চালু না হয়।

"use strict";

const vscode = require("vscode");
const path = require("path");
const { parseJson, bn } = require("./josnaCli");

const PREFIX = "ঠিক করে দাও: ";
const DEBOUNCE_MS = 150;
const TIMEOUT = 15000;
const MAX_FIXES = 5;

const isOurs = (diag) => String(diag.source || "").startsWith("জোছনা");

const splitLines = (text) => text.split(/\r?\n/);

/**
 * পুরো ফাইল নয়, শুধু বদলে যাওয়া লাইনগুলো বদলানোর সম্পাদনা (এতে Ctrl+Z আর কার্সর ঠিক থাকে)।
 * @returns {{start: number[], end: number[], text: string} | undefined}
 */
function lineEdit(oldText, newText, eol) {
  const before = splitLines(oldText);
  const after = splitLines(newText);
  let head = 0;
  while (head < before.length && head < after.length && before[head] === after[head]) head++;
  let tail = 0;
  while (tail < before.length - head && tail < after.length - head &&
         before[before.length - 1 - tail] === after[after.length - 1 - tail]) tail++;
  const removed = before.slice(head, before.length - tail);
  const added = after.slice(head, after.length - tail);
  if (!removed.length && !added.length) return undefined;
  const endOf = (line) => [line, before[line].length];
  const last = before.length - tail - 1; // বদলে যাওয়া শেষ পুরনো লাইন
  if (removed.length && added.length) return { start: [head, 0], end: endOf(last), text: added.join(eol) };
  if (added.length) {
    if (tail) return { start: [head, 0], end: [head, 0], text: added.join(eol) + eol };
    return { start: endOf(before.length - 1), end: endOf(before.length - 1), text: eol + added.join(eol) };
  }
  if (tail) return { start: [head, 0], end: [last + 1, 0], text: "" };
  return { start: head ? endOf(head - 1) : [0, 0], end: endOf(before.length - 1), text: "" };
}

const oneLine = (value) => [].concat(value || []).join(" ⏎ ").trim();

function activateQuickFix(context, cli) {
  const cache = new Map(); // ফাইল → {version, lines: Map(লাইন → সমাধান)}
  const pending = new Map(); // একই অনুরোধ দুবার চালু না করা
  let warned = false;

  function cached(doc, line) {
    const entry = cache.get(doc.uri.toString());
    return entry && entry.version === doc.version ? entry.lines.get(line) : undefined;
  }

  function remember(doc, version, line, fixes) {
    const key = doc.uri.toString();
    let entry = cache.get(key);
    if (!entry || entry.version !== version) cache.set(key, (entry = { version, lines: new Map() }));
    entry.lines.set(line, fixes);
  }

  async function search(doc, line, token) {
    await new Promise((resolve) => setTimeout(resolve, DEBOUNCE_MS));
    if (token.isCancellationRequested) return undefined;
    const ready = await cli.requireNew();
    if (!ready.ok) {
      if (!warned) vscode.window.showWarningMessage(ready.message);
      warned = true;
      return undefined;
    }
    const version = doc.version;
    const name = doc.isUntitled ? "শিরোনামহীন.jn" : doc.uri.fsPath;
    const result = await cli.run(["-m", "josna", "fix", "--json", "--stdin", name, "--line", String(line)],
      { input: doc.getText(), timeout: TIMEOUT, token });
    const data = parseJson(result.stdout);
    if (!data || !Array.isArray(data.fixes) || doc.version !== version) return undefined;
    const fixes = data.fixes
      .filter((f) => f && typeof f.title === "string" && typeof f.new_source === "string")
      .slice(0, MAX_FIXES);
    remember(doc, version, line, fixes);
    return fixes;
  }

  /** অপেক্ষাকারী সবাই সরে গেলে (কার্সর সরে গেছে) পাইথন থামানো হয় */
  function find(doc, line, token) {
    const known = cached(doc, line);
    if (known) return Promise.resolve(known);
    if (token.isCancellationRequested) return Promise.resolve(undefined);
    const key = `${doc.uri.toString()}\n${doc.version}\n${line}`;
    let job = pending.get(key);
    if (!job) {
      const source = new vscode.CancellationTokenSource();
      job = { source, waiters: 0 };
      job.promise = search(doc, line, source.token).finally(() => {
        if (pending.get(key) === job) pending.delete(key);
        source.dispose();
      });
      pending.set(key, job);
    }
    job.waiters++;
    token.onCancellationRequested(() => {
      if (--job.waiters === 0 && pending.get(key) === job) {
        pending.delete(key);
        job.source.cancel();
      }
    });
    return job.promise;
  }

  function toEdit(doc, fix) {
    const change = lineEdit(doc.getText(), fix.new_source, doc.eol === 2 ? "\r\n" : "\n");
    if (!change) return undefined;
    const edit = new vscode.WorkspaceEdit();
    edit.replace(doc.uri, new vscode.Range(...change.start, ...change.end), change.text);
    return edit;
  }

  function toActions(doc, fixes, diagnostics) {
    const actions = [];
    for (const fix of fixes) {
      const edit = toEdit(doc, fix);
      if (!edit) continue;
      const action = new vscode.CodeAction(PREFIX + fix.title, vscode.CodeActionKind.QuickFix);
      action.edit = edit;
      action.diagnostics = diagnostics;
      action.isPreferred = fix.sure === true;
      actions.push(action);
    }
    return actions;
  }

  const provider = {
    async provideCodeActions(doc, range, ctx, token) {
      if (ctx.only && !ctx.only.contains(vscode.CodeActionKind.QuickFix)) return undefined;
      const diagnostics = ctx.diagnostics.filter(isOurs);
      if (!diagnostics.length) return undefined;
      const line = diagnostics[0].range.start.line + 1;
      let fixes = cached(doc, line);
      if (!fixes && ctx.triggerKind === vscode.CodeActionTriggerKind.Automatic) {
        const ask = new vscode.CodeAction(PREFIX + "সমাধান খোঁজো", vscode.CodeActionKind.QuickFix);
        ask.command = { command: "josna.findFix", title: ask.title, arguments: [doc.uri, line] };
        ask.diagnostics = diagnostics;
        return [ask];
      }
      if (!fixes) fixes = await find(doc, line, token);
      if (!fixes || token.isCancellationRequested) return undefined;
      return toActions(doc, fixes, diagnostics);
    },
  };

  /** বাল্বের "সমাধান খোঁজো": আগে-পরে দেখিয়ে বাছতে দাও */
  async function findFix(uri, line) {
    const doc = await vscode.workspace.openTextDocument(uri);
    const version = doc.version;
    let cancelled = false;
    warned = true; // না পাওয়া গেলে কারণটা নিচে এখানেই বলা হয়, দুবার নয়
    const fixes = await vscode.window.withProgress(
      { location: vscode.ProgressLocation.Notification, title: "সমাধান খোঁজা হচ্ছে…", cancellable: true },
      async (progress, token) => {
        const found = await find(doc, line, token);
        cancelled = token.isCancellationRequested;
        return found;
      }
    );
    if (cancelled) return;
    if (!fixes) {
      // নিজে চেয়েছেন, তাই চুপ থাকা নয়: কেন পাওয়া গেল না বলা
      const ready = await cli.requireNew();
      vscode.window.showWarningMessage(ready.ok ? "সমাধান খোঁজা যায়নি। আবার চেষ্টা করুন।" : ready.message);
      return;
    }
    const items = fixes
      .filter((fix) => lineEdit(doc.getText(), fix.new_source, "\n"))
      .map((fix) => ({
        label: PREFIX + fix.title,
        description: `লাইন ${bn(fix.line || line)}` + (fix.sure === true ? "" : " — নিশ্চিত নয়, ভেবে দেখুন"),
        detail: `আগে: ${oneLine(fix.before)}   পরে: ${oneLine(fix.after)}`,
        fix,
      }));
    if (!items.length) {
      vscode.window.showInformationMessage(
        `${path.basename(doc.fileName)}: এই ভুলের কোনো নিরাপদ সমাধান পাওয়া যায়নি। জোছনা সহকারীর "ভুল বোঝাও" বোতাম চাপুন।`);
      return;
    }
    const picked = await vscode.window.showQuickPick(items, { title: "ঠিক করে দাও", placeHolder: "যেটা চান বেছে নিন" });
    if (!picked) return;
    if (doc.version !== version) {
      vscode.window.showWarningMessage("এর মধ্যে ফাইল বদলে গেছে, তাই কিছু বদলানো হলো না। আবার চেষ্টা করুন।");
      return;
    }
    await vscode.workspace.applyEdit(toEdit(doc, picked.fix));
  }

  context.subscriptions.push(
    vscode.languages.registerCodeActionsProvider({ language: "josna" }, provider,
      { providedCodeActionKinds: [vscode.CodeActionKind.QuickFix] }),
    vscode.commands.registerCommand("josna.findFix", findFix),
    vscode.workspace.onDidCloseTextDocument((doc) => cache.delete(doc.uri.toString()))
  );
  return { provider, findFix, reset() { cache.clear(); warned = false; } };
}

module.exports = { activateQuickFix, lineEdit };
