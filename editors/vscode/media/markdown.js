// এআই এর উত্তরের ```কোড``` অংশ আলাদা করা। ওয়েবভিউ আর এক্সটেনশন দুটোই এটা ব্যবহার করে,
// তাই "কোন কোড ব্লক" নম্বরটা দুই জায়গায় একই থাকে।
"use strict";

(function (root) {
  /** @returns {Array<{type: "text"|"code", text: string, closed?: boolean}>} */
  function splitBlocks(text) {
    const blocks = [];
    let lines = [];
    let fence = null; // কোড ব্লকের ভিতরে থাকলে তার শুরুর ইন্ডেন্ট
    const flush = (closed) => {
      const body = lines.join("\n");
      if (fence !== null) blocks.push({ type: "code", text: body, closed });
      else if (body.trim()) blocks.push({ type: "text", text: body.trim() });
      lines = [];
    };
    for (const line of String(text || "").replace(/\r\n?/g, "\n").split("\n")) {
      const mark = /^([ \t]*)```([^`]*)$/.exec(line);
      if (mark && (fence === null || !mark[2].trim())) {
        const opening = fence === null;
        flush(true);
        fence = opening ? mark[1].length : null;
      } else if (fence) {
        lines.push(line.replace(new RegExp(`^[ \\t]{0,${fence}}`), ""));
      } else {
        lines.push(line);
      }
    }
    flush(false); // উত্তর আসার মাঝখানে বন্ধ না হওয়া ব্লকও কোড হিসেবেই থাকে
    return blocks;
  }

  if (typeof module !== "undefined" && module.exports) module.exports = { splitBlocks };
  else root.JosnaMarkdown = { splitBlocks };
})(this);
