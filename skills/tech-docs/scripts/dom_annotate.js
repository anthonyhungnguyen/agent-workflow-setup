(() => {
  'use strict';

  const OVERLAY_ID = 'techdocs-overlay-root';

  const PII_RULES = [
    {
      type: 'token',
      regex: /(?:(?:sk|pk|ghp|gho|ghu|ghs|xoxb|xoxp|AIza)[-_A-Za-z0-9]{12,}|eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}|Bearer\s+[A-Za-z0-9._-]{16,})/g,
    },
    {
      type: 'email',
      regex: /[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi,
    },
    {
      type: 'card',
      regex: /\b(?:\d[ -]?){13,16}\b/g,
      validate: (match) => {
        const digits = match.replace(/\D/g, '');
        return digits.length >= 13 && digits.length <= 16;
      },
    },
    {
      type: 'phone',
      regex: /(?:(?<!\d)\+\d{1,3}[\s.-]?(?:\(0\)[\s.-]?)?\d{2,4}(?:[\s.-]?\d{2,4}){1,3}|(?<!\d)(?:0|\(\d{2,4}\))[\s.-]?\d{2,4}(?:[\s.-]?\d{2,4}){1,3})/g,
      validate: (match) => {
        const digits = match.replace(/\D/g, '');
        return digits.length >= 9 && digits.length <= 15;
      },
    },
  ];

  function findPIIMatches(text) {
    const rawMatches = [];
    for (const rule of PII_RULES) {
      const re = new RegExp(rule.regex.source, rule.regex.flags);
      let m;
      while ((m = re.exec(text)) !== null) {
        const value = m[0];
        if (!value) {
          re.lastIndex += 1;
          continue;
        }
        if (rule.validate && !rule.validate(value)) {
          continue;
        }
        rawMatches.push({
          start: m.index,
          end: m.index + value.length,
          type: rule.type,
        });
      }
    }
    rawMatches.sort((a, b) => a.start - b.start || (b.end - b.start) - (a.end - a.start));
    const filtered = [];
    let cursor = 0;
    for (const item of rawMatches) {
      if (item.start >= cursor) {
        filtered.push(item);
        cursor = item.end;
      }
    }
    return filtered;
  }

  function applyElementBlur(el, blurPx) {
    if (!el || el.hasAttribute('data-techdocs-masked')) return false;
    el.setAttribute('data-techdocs-orig-filter', el.style.filter || '');
    el.setAttribute('data-techdocs-masked', '1');
    el.style.filter = `blur(${blurPx}px)`;
    return true;
  }

  function maskPII(options = {}) {
    if (typeof document === 'undefined') {
      throw new Error('maskPII requires a browser DOM');
    }
    const {
      selectors = [],
      autoDetect = true,
      blurPx = 6,
    } = options;

    let maskedCount = 0;
    const matchedTypes = new Set();

    for (const sel of selectors) {
      const nodes = document.querySelectorAll(sel);
      for (const el of nodes) {
        if (applyElementBlur(el, blurPx)) {
          maskedCount += 1;
          matchedTypes.add('selector');
        }
      }
    }

    if (autoDetect) {
      const inputs = document.querySelectorAll('input, textarea');
      for (const input of inputs) {
        if (input.closest(`#${OVERLAY_ID}`) || input.hasAttribute('data-techdocs-masked')) {
          continue;
        }
        const typeAttr = (input.getAttribute('type') || '').toLowerCase();
        const val = input.value || '';
        if (typeAttr === 'password' || typeAttr === 'email' || typeAttr === 'tel') {
          if (applyElementBlur(input, blurPx)) {
            maskedCount += 1;
            matchedTypes.add(typeAttr === 'password' ? 'secret' : typeAttr);
          }
          continue;
        }
        if (val) {
          const valMatches = findPIIMatches(val);
          if (valMatches.length > 0 && applyElementBlur(input, blurPx)) {
            maskedCount += 1;
            for (const m of valMatches) matchedTypes.add(m.type);
          }
        }
      }

      const skipTags = new Set(['SCRIPT', 'STYLE', 'NOSCRIPT', 'SVG']);
      const walker = document.createTreeWalker(
        document.body || document.documentElement,
        NodeFilter.SHOW_TEXT,
        {
          acceptNode(node) {
            if (!node.nodeValue || !node.nodeValue.trim()) {
              return NodeFilter.FILTER_REJECT;
            }
            const parent = node.parentElement;
            if (!parent) return NodeFilter.FILTER_REJECT;
            if (skipTags.has(parent.tagName)) return NodeFilter.FILTER_REJECT;
            if (parent.closest(`#${OVERLAY_ID}, [data-techdocs-pii], [data-techdocs-masked]`)) {
              return NodeFilter.FILTER_REJECT;
            }
            return NodeFilter.FILTER_ACCEPT;
          },
        }
      );

      const textNodes = [];
      let current;
      while ((current = walker.nextNode()) !== null) {
        textNodes.push(current);
      }

      for (const node of textNodes) {
        const text = node.nodeValue;
        const matches = findPIIMatches(text);
        if (matches.length === 0) continue;

        const frag = document.createDocumentFragment();
        let lastIndex = 0;
        for (const m of matches) {
          if (m.start > lastIndex) {
            frag.appendChild(document.createTextNode(text.slice(lastIndex, m.start)));
          }
          const span = document.createElement('span');
          span.setAttribute('data-techdocs-pii', '1');
          span.style.filter = `blur(${blurPx}px)`;
          span.style.display = 'inline-block';
          span.style.userSelect = 'none';
          span.textContent = text.slice(m.start, m.end);
          frag.appendChild(span);
          maskedCount += 1;
          matchedTypes.add(m.type);
          lastIndex = m.end;
        }
        if (lastIndex < text.length) {
          frag.appendChild(document.createTextNode(text.slice(lastIndex)));
        }
        if (node.parentNode) {
          node.parentNode.replaceChild(frag, node);
        }
      }
    }

    return {
      maskedCount,
      matchedTypes: Array.from(matchedTypes),
    };
  }

  function annotate(items = [], options = {}) {
    if (typeof document === 'undefined') {
      throw new Error('annotate requires a browser DOM');
    }
    const {
      defaultColor = '#E11D48',
      padding = 4,
      strokeWidth = 2.5,
    } = options;

    const existing = document.getElementById(OVERLAY_ID);
    if (existing) existing.remove();

    const root = document.createElement('div');
    root.id = OVERLAY_ID;
    root.style.position = 'fixed';
    root.style.inset = '0';
    root.style.pointerEvents = 'none';
    root.style.zIndex = '2147483647';

    let annotatedCount = 0;
    const missingSelectors = [];

    for (const item of items) {
      let rawRect = item && item.rect ? item.rect : null;
      if (!rawRect && item && item.selector) {
        const el = document.querySelector(item.selector);
        if (!el) {
          missingSelectors.push(item.selector);
          continue;
        }
        const domRect = el.getBoundingClientRect();
        rawRect = {
          x: domRect.left,
          y: domRect.top,
          w: domRect.width,
          h: domRect.height,
        };
      }
      if (!rawRect || rawRect.w <= 0 || rawRect.h <= 0) {
        if (item && item.selector) missingSelectors.push(item.selector);
        continue;
      }

      const color = (item && item.color) || defaultColor;
      const pad = typeof (item && item.padding) === 'number' ? item.padding : padding;

      const left = Math.max(0, rawRect.x - pad);
      const top = Math.max(0, rawRect.y - pad);
      const width = rawRect.w + pad * 2;
      const height = rawRect.h + pad * 2;

      const box = document.createElement('div');
      box.style.position = 'fixed';
      box.style.left = `${left}px`;
      box.style.top = `${top}px`;
      box.style.width = `${width}px`;
      box.style.height = `${height}px`;
      box.style.border = `${strokeWidth}px solid ${color}`;
      box.style.borderRadius = '6px';
      box.style.boxShadow = '0 0 0 2px rgba(255,255,255,0.85), 0 2px 8px rgba(0,0,0,0.18)';
      box.style.boxSizing = 'border-box';
      root.appendChild(box);

      if (item && item.step !== undefined && item.step !== null && String(item.step) !== '') {
        const badgeSize = 24;
        const badge = document.createElement('div');
        badge.textContent = String(item.step);
        badge.style.position = 'fixed';
        badge.style.left = `${Math.max(4, left - badgeSize / 2)}px`;
        badge.style.top = `${Math.max(4, top - badgeSize / 2)}px`;
        badge.style.width = `${badgeSize}px`;
        badge.style.height = `${badgeSize}px`;
        badge.style.borderRadius = '9999px';
        badge.style.backgroundColor = color;
        badge.style.color = '#FFFFFF';
        badge.style.fontFamily = '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif';
        badge.style.fontSize = '13px';
        badge.style.fontWeight = '700';
        badge.style.lineHeight = '20px';
        badge.style.display = 'flex';
        badge.style.alignItems = 'center';
        badge.style.justifyContent = 'center';
        badge.style.border = '2px solid #FFFFFF';
        badge.style.boxShadow = '0 2px 6px rgba(0,0,0,0.28)';
        badge.style.boxSizing = 'border-box';
        root.appendChild(badge);
      }

      annotatedCount += 1;
    }

    (document.body || document.documentElement).appendChild(root);

    return {
      annotatedCount,
      missingSelectors,
    };
  }

  function clear() {
    if (typeof document === 'undefined') return;

    const existing = document.getElementById(OVERLAY_ID);
    if (existing) existing.remove();

    const piiSpans = document.querySelectorAll('[data-techdocs-pii]');
    const parentsToNormalize = new Set();
    for (const span of piiSpans) {
      const parent = span.parentNode;
      if (!parent) continue;
      parent.replaceChild(document.createTextNode(span.textContent || ''), span);
      parentsToNormalize.add(parent);
    }
    for (const parent of parentsToNormalize) {
      parent.normalize();
    }

    const maskedEls = document.querySelectorAll('[data-techdocs-masked]');
    for (const el of maskedEls) {
      const orig = el.getAttribute('data-techdocs-orig-filter') || '';
      el.style.filter = orig;
      el.removeAttribute('data-techdocs-orig-filter');
      el.removeAttribute('data-techdocs-masked');
    }
  }

  const api = {
    maskPII,
    annotate,
    clear,
    _findPIIMatches: findPIIMatches,
  };

  if (typeof window !== 'undefined') {
    window.__techDocs = api;
  }
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  }
})();
