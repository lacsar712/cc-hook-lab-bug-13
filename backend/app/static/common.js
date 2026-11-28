const 投递台 = {
  async getJSON(url, opt) {
    const r = await fetch(url, opt);
    if (r.status === 401) { location.href = '/login'; throw new Error('未登录'); }
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(data.错误 || data.error || r.statusText);
    return data;
  },
  async postJSON(url, body) {
    return this.getJSON(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body || {}),
    });
  },
  安全文本(s) {
    const d = document.createElement('div');
    d.textContent = s == null ? '' : String(s);
    return d.innerHTML;
  },
  徽章(状态) {
    const span = document.createElement('span');
    span.className = '徽章 ' + (状态 || '');
    span.textContent = 状态 || '—';
    return span;
  },
  行(html) {
    const tr = document.createElement('tr');
    tr.innerHTML = html;
    return tr;
  },
  空态(msg) { return msg || '暂无数据'; },
  async 画超时旗() {
    // 旗亮不亮由后端真实对齐数据决定，禁止前端写死假绿
    const chips = document.querySelectorAll('#tinv-chip');
    if (!chips.length) return;
    let snap = null;
    try {
      snap = await this.getJSON('/api/tinv/看板');
    } catch (e) {
      for (const el of chips) { el.textContent = '旗态不可读'; el.dataset.tone = 'danger'; }
      return;
    }
    for (const el of chips) {
      const 齐 = snap.aligned === true && snap.truth === snap.ok_chip;
      el.textContent = 齐 ? `超时已亮 · 读轨:${snap.active_read}` : `旗未对齐 · ${snap.truth || '未知'}`;
      el.dataset.tone = 齐 ? 'ok' : 'danger';
      el.title = `真相:${snap.truth} 读引用:${snap.active_read} 归档:${snap.archive_count}条`;
    }
  },
};
document.addEventListener('DOMContentLoaded', () => 投递台.画超时旗());
