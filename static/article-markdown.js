function normalizeArticleSource(source) {
  const lines = source.replace(/\r\n?/g, '\n').split('\n');
  // Older AI pastes sometimes nested a fenced program inside a same-length
  // Markdown fence. Leave valid, intentionally fenced examples alone.
  const wrapper = lines.findIndex(line => /^```(?:markdown|md)\s*$/i.test(line));
  if (wrapper >= 0 && /^# /.test(lines[wrapper + 1])) {
    const fences = [];
    for (let i = wrapper + 1; i < lines.length; i++) {
      if (/^```(?!`)/.test(lines[i])) fences.push(i);
    }
    if (fences.length >= 3 && /^```\w/.test(lines[fences[0]]) &&
        fences.slice(1).every(i => /^```\s*$/.test(lines[i])) && fences.length <= 4) {
      lines[wrapper] = lines[fences[2]] = '';
      if (fences.length === 4 && !lines.slice(fences[3]+1).join('').trim()) lines[fences[3]] = '';
    }
  }

  // Recover rows split by paragraph tags, only around a matching GFM divider.
  let fence = '';
  for (let i = 0; i < lines.length; i++) {
    const marker = lines[i].match(/^ {0,3}(`{3,}|~{3,})(.*)$/);
    if (marker) {
      if (!fence) fence = marker[1];
      else if (marker[1].startsWith(fence) && !marker[2].trim()) fence = '';
      continue;
    }
    if (fence || !/^\|(?:\s*:?-+:?\s*\|){2,}$/.test(lines[i].trimEnd())) continue;
    const width = lines[i].split('|').length - 2;
    let start = i - 1;
    while (start > 0 && !lines[start].startsWith('|') && i - start < 8 * width) start--;
    if (!/^\|.*\|\s*$/.test(lines.slice(start,i).join(' ')) || start === i - 1) continue;
    const compact = row => row.join(' ').split('|').map(s => s.trim()).join(' | ').trim();
    const head = compact(lines.slice(start,i));
    if (head.split('|').length !== width + 2) continue;
    const table = [head, lines[i]];
    let end = i + 1;
    while (/^\|\s*$/.test(lines[end])) {
      let last = end + 1;
      while (last < lines.length && last-end < 8*width && !/^ +\|$/.test(lines[last])) last++;
      if (!/^ +\|$/.test(lines[last])) break;
      // Interior cell separators include a space after the pipe.
      const row = compact(lines.slice(end,last+1));
      if (row.split('|').length !== width + 2) break;
      table.push(row);
      end = last + 1;
    }
    if (table.length > 2) {
      lines.splice(start, end-start, ...table);
      i = start + table.length - 1;
    }
  }
  return lines.join('\n');
}

function renderArticleMarkdown(source) {
  source = normalizeArticleSource(source);
  const formulas = [];
  let prefix = 'MATHPLACEHOLDER';
  while (source.includes(prefix)) prefix += 'X';
  // Match code first, so examples containing math delimiters stay literal.
  const tokens = /(^ {0,3}(`{3,}|~{3,})[^\n]*\n[\s\S]*?^ {0,3}\2[ \t]*(?=\n|$))|(`+)([^`]|(?!\3)`)*?\3|(^[ \t]{4}[^\n]*(?:\n|$))|\\\$|\$\$([\s\S]*?)\$\$|\\\[([\s\S]*?)\\\]|\\\(([^\n]*?)\\\)|\$([^\s$](?:[^\n$]*?[^\s$])?)\$/gm;
  const protectedText = source.replace(tokens, (match) => {
    let tex, display;
    if (match.startsWith('$$')) { tex = match.slice(2, -2); display = true; }
    else if (match.startsWith('\\[')) { tex = match.slice(2, -2); display = true; }
    else if (match.startsWith('\\(')) { tex = match.slice(2, -2); display = false; }
    else if (match.startsWith('$')) { tex = match.slice(1, -1); display = false; }
    else return match;
    const key = prefix + formulas.length + 'END';
    formulas.push({ original: match, tex, display });
    return display ? '\n\n' + key + '\n\n' : key;
  });

  const root = document.createElement('div');
  if (!window.marked || !window.DOMPurify) {
    root.className = 'source-fallback';
    root.textContent = source;
    return root.outerHTML;
  }
  const html = marked.parse(protectedText, { breaks: true, headerIds: false, mangle: false });
  root.append(DOMPurify.sanitize(html, {
    RETURN_DOM_FRAGMENT: true, USE_PROFILES: {html: true},
    FORBID_TAGS: ['style','form','button','textarea','select'],
    FORBID_ATTR: ['style','id','name','form','formaction']
  }));
  root.querySelectorAll('input').forEach(input => {
    if (input.type === 'checkbox') input.disabled = true;
    else input.remove();
  });
  // Replace only text nodes, never markup inside a link or image attribute.
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  const nodes = [];
  while (walker.nextNode()) {
    if (walker.currentNode.data.includes(prefix)) nodes.push(walker.currentNode);
  }
  const pattern = new RegExp(prefix + '([0-9]+)END', 'g');
  for (const node of nodes) {
    const parts = node.data.split(pattern);
    const fragment = document.createDocumentFragment();
    parts.forEach((part, i) => {
      if (i % 2 === 0) return fragment.append(part);
      const {tex, display, original} = formulas[Number(part)];
      if (!window.katex || node.parentElement.closest('code,pre')) return fragment.append(original);
      const span = document.createElement('span');
      katex.render(tex.trim(), span, {
        displayMode: display, throwOnError: false, trust: false, maxExpand: 1000, maxSize: 20
      });
      fragment.append(span);
    });
    node.replaceWith(fragment);
  }
  if (window.hljs) root.querySelectorAll('pre code').forEach(code => {
    const language = Array.from(code.classList).find(c => c.startsWith('language-'))?.slice(9);
    if (language && hljs.getLanguage(language)) {
      code.innerHTML = hljs.highlight(code.textContent, {language}).value;
    }
  });
  return root.innerHTML;
}
