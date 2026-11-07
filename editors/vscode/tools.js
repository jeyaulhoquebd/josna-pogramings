// জোছনা: ডিবাগার, সংজ্ঞায় যাও (F12), সব ব্যবহার, নাম বদল (F2), রূপরেখা, কোড সাজানো,
// আর পাইথন থেকে জোছনায় রূপান্তর।
//
// ডিবাগার: পাইথনের debugpy নিজেই VS Code এর ডিবাগ প্রোটোকল (DAP) বোঝে। জোছনা লাইন বদলায় না,
// তাই .jn ফাইলের লাইনে breakpoint দিলে ঠিক সেখানেই থামে, আর চলকগুলো বাংলা নামেই দেখা যায়।

"use strict";

const vscode = require("vscode");
const cp = require("child_process");
const fs = require("fs");
const path = require("path");

function rangeOf(loc) {
  const line = Math.max(0, (loc.line || 1) - 1);
  return new vscode.Range(line, loc.col || 0, line, loc.end_col || loc.col || 0);
}

/**
 * @param {vscode.ExtensionContext} context
 * @param {{request: (p: object) => Promise<object>}} server
 * @param {{pythonCommand: () => string, josnaEnv: (extra?: object) => object}} env
 */
function activateTools(context, server, env) {
  const selector = { language: "josna" };
  const base = (doc, pos) => ({
    path: doc.isUntitled ? "<জোছনা>" : doc.uri.fsPath,
    source: doc.getText(),
    line: pos ? pos.line + 1 : 1,
    col: pos ? pos.character : 0,
  });
  const ask = async (payload) => {
    try {
      return await server.request(payload);
    } catch (e) {
      return undefined;
    }
  };
  const toLocation = (doc, loc) => {
    const uri = !loc.path || loc.path.startsWith("<") ? doc.uri : vscode.Uri.file(loc.path);
    return new vscode.Location(uri, rangeOf(loc));
  };

  // ── সংজ্ঞায় যাও, সব ব্যবহার, নাম বদল ──
  const definition = {
    async provideDefinition(doc, pos) {
      const reply = await ask(Object.assign(base(doc, pos), { op: "definition" }));
      return ((reply && reply.locations) || []).map((loc) => toLocation(doc, loc));
    },
  };
  const references = {
    async provideReferences(doc, pos) {
      const reply = await ask(Object.assign(base(doc, pos), { op: "references" }));
      return ((reply && reply.locations) || []).map((loc) => new vscode.Location(doc.uri, rangeOf(loc)));
    },
  };
  const rename = {
    async prepareRename(doc, pos) {
      const word = doc.getWordRangeAtPosition(pos);
      if (!word) throw new Error("এখানে বদলানোর মতো কোনো নাম নেই");
      return word;
    },
    async provideRenameEdits(doc, pos, newName) {
      const reply = await ask(Object.assign(base(doc, pos), { op: "rename", new_name: newName }));
      if (!reply) return undefined;
      if (reply.error_bn) throw new Error(reply.error_bn);
      const edit = new vscode.WorkspaceEdit();
      for (const loc of reply.edits || []) edit.replace(doc.uri, rangeOf(loc), reply.text);
      return edit;
    },
  };

  // ── রূপরেখা (Outline, Ctrl+Shift+O) ──
  const KIND = { class: "Class", function: "Function", method: "Method", variable: "Variable", constant: "Constant" };
  const toSymbol = (s) => {
    const full = new vscode.Range(s.line - 1, 0, Math.max(s.line, s.end_line || s.line) - 1, 1000);
    const pick = new vscode.Range(s.line - 1, s.col, s.line - 1, s.end_col || s.col);
    const sym = new vscode.DocumentSymbol(s.name, "", vscode.SymbolKind[KIND[s.kind] || "Variable"], full, pick);
    sym.children = (s.children || []).map(toSymbol);
    return sym;
  };
  const symbols = {
    async provideDocumentSymbols(doc) {
      const reply = await ask(Object.assign(base(doc), { op: "symbols" }));
      return ((reply && reply.symbols) || []).map(toSymbol);
    },
  };

  // ── কোড সাজানো (Shift+Alt+F) ──
  const formatting = {
    async provideDocumentFormattingEdits(doc) {
      const reply = await ask(Object.assign(base(doc), { op: "format" }));
      if (!reply || typeof reply.text !== "string" || reply.text === doc.getText()) return [];
      const all = new vscode.Range(0, 0, doc.lineCount, 0);
      return [vscode.TextEdit.replace(all, reply.text)];
    },
  };

  // ── পাইথন থেকে জোছনায় রূপান্তর ──
  async function convertPython(uri) {
    let doc;
    if (uri && uri.fsPath) doc = await vscode.workspace.openTextDocument(uri);
    else if (vscode.window.activeTextEditor) doc = vscode.window.activeTextEditor.document;
    if (!doc || !(doc.languageId === "python" || doc.fileName.endsWith(".py"))) {
      vscode.window.showWarningMessage("একটি পাইথন (.py) ফাইল খুলে তারপর রূপান্তর করুন।");
      return;
    }
    const editor = vscode.window.activeTextEditor;
    const selection = editor && editor.document === doc && !editor.selection.isEmpty ? editor.selection : undefined;
    const source = selection ? doc.getText(selection) : doc.getText();
    const reply = await ask({ op: "convert", source, path: doc.fileName });
    if (!reply) {
      vscode.window.showErrorMessage("জোছনা সার্ভার চালু হয়নি — josna ইনস্টল আছে কিনা দেখুন।");
      return;
    }
    if (reply.error_bn) {
      vscode.window.showErrorMessage(reply.error_bn);
      return;
    }
    if (selection) {
      const opened = await vscode.workspace.openTextDocument({ language: "josna", content: reply.text });
      await vscode.window.showTextDocument(opened, vscode.ViewColumn.Beside);
      return;
    }
    const target = doc.fileName.replace(/\.py$/i, "") + ".jn";
    if (fs.existsSync(target)) {
      const ok = await vscode.window.showWarningMessage(
        `${path.basename(target)} আগে থেকেই আছে। নতুন করে লিখব?`, { modal: true }, "হ্যাঁ, লেখো");
      if (!ok) return;
    }
    fs.writeFileSync(target, reply.text, "utf8");
    const opened = await vscode.workspace.openTextDocument(target);
    await vscode.window.showTextDocument(opened, vscode.ViewColumn.Beside);
    vscode.window.showInformationMessage(`রূপান্তর হয়েছে: ${path.basename(target)} (মূল পাইথন কোডের সাথে মিলিয়ে যাচাই করা)`);
  }

  // ── ডিবাগার ──
  function hasDebugpy() {
    try {
      const r = cp.spawnSync(env.pythonCommand(), ["-c", "import debugpy"], { env: env.josnaEnv(), timeout: 15000 });
      return r.status === 0;
    } catch (e) {
      return false;
    }
  }

  const debugConfig = {
    resolveDebugConfiguration(folder, config) {
      if (!config.type && !config.request && !config.name) {
        const editor = vscode.window.activeTextEditor;
        if (!editor || editor.document.languageId !== "josna") return undefined;
        config = { type: "josna", request: "launch", name: "জোছনা: এই ফাইল ডিবাগ করো", program: "${file}" };
      }
      return config;
    },
    resolveDebugConfigurationWithSubstitutedVariables(folder, config) {
      const program = config.program;
      if (!program || !program.endsWith(".jn")) {
        vscode.window.showWarningMessage("ডিবাগ করার জন্য একটি .jn ফাইল দিন (program)।");
        return undefined;
      }
      const extra = { PYTHONIOENCODING: "utf-8" };
      const merged = env.josnaEnv(extra);
      if (merged.PYTHONPATH) extra.PYTHONPATH = merged.PYTHONPATH;
      return Object.assign(config, {
        module: "josna",
        args: [program].concat(config.args || []),
        cwd: config.cwd || (folder ? folder.uri.fsPath : path.dirname(program)),
        python: [env.pythonCommand()],
        console: config.console || "integratedTerminal",
        justMyCode: config.justMyCode !== undefined ? config.justMyCode : true,
        // জোছনার নিজের ভিতরের কোডে ঢুকে না পড়ে, শুধু আপনার .jn কোডে থামে
        rules: (config.rules || []).concat([{ module: "josna", include: false }]),
        env: Object.assign({}, extra, config.env || {}),
        stopOnEntry: !!config.stopOnEntry,
      });
    },
  };

  const adapterFactory = {
    createDebugAdapterDescriptor() {
      if (!hasDebugpy()) {
        vscode.window.showErrorMessage(
          "ডিবাগ করতে debugpy লাগবে। টার্মিনালে একবার চালান:  pip install debugpy");
        return undefined;
      }
      return new vscode.DebugAdapterExecutable(env.pythonCommand(), ["-m", "debugpy.adapter"], {
        env: env.josnaEnv(),
      });
    },
  };

  async function debugFile(uri) {
    const file = uri && uri.fsPath ? uri.fsPath : vscode.window.activeTextEditor && vscode.window.activeTextEditor.document.fileName;
    if (!file || !file.endsWith(".jn")) {
      vscode.window.showWarningMessage("একটি .jn ফাইল খুলে তারপর ডিবাগ করুন।");
      return;
    }
    const doc = vscode.workspace.textDocuments.find((d) => d.fileName === file);
    if (doc && doc.isDirty) await doc.save();
    const folder = vscode.workspace.getWorkspaceFolder(vscode.Uri.file(file));
    await vscode.debug.startDebugging(folder, {
      type: "josna", request: "launch", name: "জোছনা ডিবাগ", program: file,
    });
  }

  context.subscriptions.push(
    vscode.languages.registerDefinitionProvider(selector, definition),
    vscode.languages.registerReferenceProvider(selector, references),
    vscode.languages.registerRenameProvider(selector, rename),
    vscode.languages.registerDocumentSymbolProvider(selector, symbols),
    vscode.languages.registerDocumentFormattingEditProvider(selector, formatting),
    vscode.commands.registerCommand("josna.convertPython", convertPython),
    vscode.commands.registerCommand("josna.debug", debugFile),
    vscode.debug.registerDebugConfigurationProvider("josna", debugConfig),
    vscode.debug.registerDebugAdapterDescriptorFactory("josna", adapterFactory)
  );
  return { definition, references, rename, symbols, formatting, debugConfig, convertPython };
}

module.exports = { activateTools };
