// জোছনা: নতুন প্রজেক্ট (নমুনা থেকে), প্রোগ্রামের লিংক, পাঠ ও কোর্স, আর শুরুর সাহায্য।

"use strict";

const vscode = require("vscode");
const fs = require("fs");
const path = require("path");
const { parseJson, bn } = require("./josnaCli");
const { runInProgramTerminal } = require("./terminal");
const { josnaEditor, isJosnaDoc } = require("./assistant");

const STARTER = '# আমার প্রথম জোছনা প্রোগ্রাম। চালাতে F5 চাপুন।\nনাম = "জোছনা"\nদেখাও("স্বাগতম,", নাম)\n';
const MISTAKE = "# এই কোডে একটা ভুল আছে। লাল দাগের উপর মাউস রাখুন, তারপর বাল্বে চাপ দিন।\n" +
  'নম্বর = ৭৫\nযদি নম্বর >= ৩৩\n    দেখাও("পাস")\n';
const SHARE_NOTE = "যাঁর কাছে এই লিংক থাকবে, তিনি আপনার কোড পড়তে পারবেন।";

const workspaceFolder = () => {
  const folder = (vscode.workspace.workspaceFolders || [])[0];
  return folder && folder.uri.fsPath;
};

/** প্রজেক্টের নাম একটাই ফোল্ডারের নাম হতে হবে; ভুল থাকলে বার্তা, নইলে undefined */
function nameProblem(parent, name) {
  if (!name.trim()) return "একটা নাম দিন।";
  if (name !== name.trim() || /[\\/:*?"<>|\x00-\x1f]/.test(name) || /^[-.]|\.$/.test(name)) {
    return 'নামে \\ / : * ? " < > | চলবে না; - বা . দিয়ে শুরু করা যাবে না।';
  }
  if (name.length > 60) return "নামটা ছোট করুন।";
  if (fs.existsSync(path.join(parent, name))) return "এই নামে ফাইল বা ফোল্ডার আগে থেকেই আছে।";
  return undefined;
}

const lastLine = (text) => String(text || "").trim().split("\n").pop().slice(0, 300);

async function pickTemplate(cli) {
  const result = await cli.run(["-m", "josna", "new", "--list", "--json"]);
  const list = parseJson(result.stdout);
  if (!Array.isArray(list)) {
    vscode.window.showErrorMessage(cli.explain(result) || "নমুনার তালিকা পাওয়া যায়নি।");
    return undefined;
  }
  const items = [{ label: "খালি প্রজেক্ট", detail: "একটি main.jn, তার পরীক্ষা আর README", id: "" }];
  for (const t of list) {
    if (!t || typeof t.id !== "string" || !t.id || t.id.startsWith("-")) continue;
    const needs = [].concat(t.needs || []).filter(Boolean).join(", ");
    items.push({ label: String(t.title || t.id), description: needs && `লাগবে: ${needs}`, detail: String(t.about || ""), id: t.id });
  }
  return vscode.window.showQuickPick(items, { title: "নতুন জোছনা প্রজেক্ট (১/৩)", placeHolder: "কোন নমুনা থেকে শুরু করবেন?", matchOnDetail: true });
}

async function newProject(cli, uri) {
  const ready = await cli.requireNew();
  if (!ready.ok) {
    vscode.window.showErrorMessage(ready.message);
    return;
  }
  const template = await pickTemplate(cli);
  if (!template) return;
  const start = (uri && uri.fsPath) || workspaceFolder();
  const chosen = await vscode.window.showOpenDialog({
    title: "নতুন জোছনা প্রজেক্ট (২/৩): কোন ফোল্ডারের ভিতরে বানাব?",
    openLabel: "এখানে বানাও",
    canSelectFolders: true,
    canSelectFiles: false,
    canSelectMany: false,
    defaultUri: start ? vscode.Uri.file(start) : undefined,
  });
  if (!chosen || !chosen.length) return;
  const parent = chosen[0].fsPath;
  const name = await vscode.window.showInputBox({
    title: "নতুন জোছনা প্রজেক্ট (৩/৩)",
    prompt: "প্রজেক্ট ফোল্ডারের নাম",
    value: template.id ? template.id : "আমার_প্রজেক্ট",
    validateInput: (value) => nameProblem(parent, value),
  });
  if (name === undefined || nameProblem(parent, name)) return;
  const args = [path.join(__dirname, "josna_run.py"), "new", name];
  if (template.id) args.push("--নমুনা", template.id);
  const result = await cli.run(args, { cwd: parent, timeout: 60000 });
  const target = path.join(parent, name);
  if (result.code !== 0 || !fs.existsSync(target)) {
    vscode.window.showErrorMessage(cli.explain(result) || lastLine(result.stderr || result.stdout) || "প্রজেক্ট বানানো যায়নি।");
    return;
  }
  const files = fs.readdirSync(target).filter((f) => f.endsWith(".jn"));
  const main = files.includes("main.jn") ? "main.jn" : files.sort()[0];
  if (main) await vscode.window.showTextDocument(await vscode.workspace.openTextDocument(path.join(target, main)));
  if (vscode.workspace.getWorkspaceFolder(vscode.Uri.file(target))) {
    vscode.window.showInformationMessage(`প্রজেক্ট তৈরি হয়েছে: ${name}`);
    return;
  }
  const open = "ফোল্ডারটি খোলো";
  const choice = await vscode.window.showInformationMessage(`প্রজেক্ট তৈরি হয়েছে: ${target}`, open);
  if (choice === open) await vscode.commands.executeCommand("vscode.openFolder", vscode.Uri.file(target));
}

async function shareLink(cli, uri) {
  let doc;
  if (uri && uri.fsPath) doc = await vscode.workspace.openTextDocument(uri);
  else if (josnaEditor()) doc = josnaEditor().document;
  if (!doc || !isJosnaDoc(doc)) {
    vscode.window.showWarningMessage("একটি .jn ফাইল খুলে তারপর লিংক বানান।");
    return;
  }
  if (doc.isUntitled) {
    vscode.window.showWarningMessage("আগে ফাইলটি .jn নামে সেভ করুন।");
    return;
  }
  if (doc.isDirty && !(await doc.save())) {
    vscode.window.showWarningMessage("ফাইলটি সেভ করা যায়নি, তাই লিংক বানানো হলো না।");
    return;
  }
  const ready = await cli.requireNew();
  if (!ready.ok) {
    vscode.window.showErrorMessage(ready.message);
    return;
  }
  const result = await cli.run(["-m", "josna", "share", doc.fileName, "--json"]);
  const data = parseJson(result.stdout);
  if (!data || typeof data.link !== "string" || !data.link.startsWith("https://")) {
    const said = data && typeof data === "object" ? data.error || data.message || data.warning : "";
    vscode.window.showErrorMessage(cli.explain(result) || said || lastLine(result.stderr) || "লিংক বানানো যায়নি।");
    return;
  }
  const copy = "লিংক কপি করো";
  const warning = typeof data.warning === "string" && data.warning ? data.warning : SHARE_NOTE;
  const choice = await vscode.window.showWarningMessage(warning,
    { modal: true, detail: warning === SHARE_NOTE ? undefined : SHARE_NOTE }, copy);
  if (choice !== copy) return;
  await vscode.env.clipboard.writeText(data.link);
  vscode.window.showInformationMessage("লিংক কপি হয়েছে।");
}

/** জোছনার নিজের এডিটর, যেখানে পাঠ, কোর্স আর বই আছে */
async function openCourse(cli, env) {
  const ready = await cli.requireNew();
  if (!ready.ok) {
    vscode.window.showErrorMessage(ready.message);
    return;
  }
  // অবিশ্বস্ত ফোল্ডার এডিটরে দেওয়া হয় না: সেখানে এডিটর নিজের ফোল্ডার নিয়েই খোলে
  const folder = vscode.workspace.isTrusted === false ? undefined : workspaceFolder();
  runInProgramTerminal(env.pythonCommand(), ["-m", "josna", "ide"].concat(folder ? [folder] : []),
    __dirname, env.josnaVars());
}

/** আগের কোনো ফাইল না ছুঁয়ে খালি নাম খুঁজে প্রথম প্রোগ্রাম; ফোল্ডার খোলা না থাকলে নতুন (না-সেভ করা) ফাইল */
async function newFile() {
  const folder = workspaceFolder();
  let doc;
  for (let i = 1; folder && !doc && i < 100; i++) {
    const file = path.join(folder, i === 1 ? "প্রথম.jn" : `প্রথম_${bn(i)}.jn`);
    try {
      fs.writeFileSync(file, STARTER, { encoding: "utf8", flag: "wx" });
    } catch (e) {
      if (e.code === "EEXIST") continue;
      break;
    }
    doc = await vscode.workspace.openTextDocument(file);
  }
  if (!doc) doc = await vscode.workspace.openTextDocument({ language: "josna", content: STARTER });
  await vscode.window.showTextDocument(doc);
}

async function practiceMistake() {
  const doc = await vscode.workspace.openTextDocument({ language: "josna", content: MISTAKE });
  await vscode.window.showTextDocument(doc);
}

/** "শুরু করুন" অংশ: গাছে কিছু নেই, তাই package.json এর viewsWelcome এর বোতামগুলো দেখায় */
function registerStartView(context) {
  const update = () => {
    const folder = workspaceFolder();
    let empty = false;
    try {
      empty = !!folder && fs.readdirSync(folder).every((name) => name.startsWith("."));
    } catch (e) {
      /* পড়া না গেলে খালি ধরা হয় না */
    }
    vscode.commands.executeCommand("setContext", "josna.emptyFolder", empty);
  };
  update();
  context.subscriptions.push(
    vscode.window.registerTreeDataProvider("josna.start", { getTreeItem: (item) => item, getChildren: () => [] }),
    vscode.workspace.onDidChangeWorkspaceFolders(update),
    vscode.workspace.onDidCreateFiles(update),
    vscode.workspace.onDidDeleteFiles(update)
  );
}

function activateProjects(context, cli, env) {
  registerStartView(context);
  context.subscriptions.push(
    vscode.commands.registerCommand("josna.newProject", (uri) => newProject(cli, uri)),
    vscode.commands.registerCommand("josna.shareLink", (uri) => shareLink(cli, uri)),
    vscode.commands.registerCommand("josna.openCourse", () => openCourse(cli, env)),
    vscode.commands.registerCommand("josna.newFile", newFile),
    vscode.commands.registerCommand("josna.practiceMistake", practiceMistake),
    vscode.commands.registerCommand("josna.walkthrough", () =>
      vscode.commands.executeCommand("workbench.action.openWalkthrough", "josna.josna-language#josnaStart"))
  );
}

module.exports = { activateProjects, nameProblem, STARTER, MISTAKE };
