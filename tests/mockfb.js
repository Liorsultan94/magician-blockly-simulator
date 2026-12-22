/* A small stand-in for Firebase Auth and Firestore (compat API), used by the tests.
   Data lives in localStorage ('mock.fs': path -> document), so pages of the same browser context share it,
   and 'storage' events make live listeners in other pages fire, like Firestore's onSnapshot.
   The signed-in user is kept per page in sessionStorage. */
(() => {
  const L = localStorage, SS = sessionStorage;
  window.FIREBASE_CONFIG = { apiKey: 'test', authDomain: 'test', projectId: 'test' };
  const err = c => Object.assign(new Error(c), { code: c });
  const clone = o => JSON.parse(JSON.stringify(o));
  /* ---------- auth ---------- */
  let cb = null;
  const cur = () => JSON.parse(SS.getItem('mock.user') || 'null');
  const accts = () => JSON.parse(L.getItem('mock.accts') || '{}');
  const setU = u => {
    SS.setItem('mock.user', JSON.stringify(u));
    const v = cur();
    v.updateProfile = async p => { Object.assign(v, p); SS.setItem('mock.user', JSON.stringify({ ...v, updateProfile: undefined })) };
    cb && cb(v);
    return v;
  };
  function GoogleAuthProvider() { this.setCustomParameters = () => {} }
  const auth = {
    onAuthStateChanged(f) { cb = f; setTimeout(() => f(cur()), 50) },
    async getRedirectResult() { return null },
    async signInWithPopup() {
      const g = window.__googleUser || { uid: 'u1', displayName: 'Test User', email: 't@x.com' };
      setU({ ...g, photoURL: '', providerData: [{ providerId: 'google.com' }] });
    },
    async signInWithEmailAndPassword(e, p) {
      const a = accts()[e];
      if (!a || a.p !== p) throw err('auth/invalid-credential');
      setU({ uid: a.uid, displayName: a.n || '', email: e, photoURL: '', providerData: [{ providerId: 'password' }] });
    },
    async createUserWithEmailAndPassword(e, p) {
      const A = accts();
      if (A[e]) throw err('auth/email-already-in-use');
      if (p.length < 6) throw err('auth/weak-password');
      A[e] = { p, uid: 'e' + Object.keys(A).length };
      L.setItem('mock.accts', JSON.stringify(A));
      const u = setU({ uid: A[e].uid, displayName: '', email: e, photoURL: '', providerData: [{ providerId: 'password' }] });
      return { user: { updateProfile: async q => { A[e].n = q.displayName; L.setItem('mock.accts', JSON.stringify(A)); u.displayName = q.displayName } } };
    },
    async sendPasswordResetEmail(e) { window.__reset = e },
    async signOut() { SS.removeItem('mock.user'); cb && cb(null) },
  };
  /* ---------- firestore ---------- */
  const load = () => JSON.parse(L.getItem('mock.fs') || '{}');
  const save = s => { L.setItem('mock.fs', JSON.stringify(s)); notify() };
  const listeners = new Set();
  const notify = () => setTimeout(() => listeners.forEach(f => f()), 0);
  addEventListener('storage', e => { if (e.key === 'mock.fs') notify() });
  let n = 0;
  const newId = () => Date.now().toString(36) + (n++).toString(36) + Math.random().toString(36).slice(2, 6);
  const snapDoc = (path, s) => ({ id: path.split('/').pop(), exists: path in s, data: () => s[path] ? clone(s[path]) : undefined });
  function docRef(path) {
    return {
      id: path.split('/').pop(), path,
      async get() { if (L.getItem('mock.failget') && path.startsWith('users/')) throw err('unavailable'); return snapDoc(path, load()) },
      async set(d, o) { const s = load(); s[path] = o && o.merge ? { ...(s[path] || {}), ...clone(d) } : clone(d); save(s) },
      async update(d) { const s = load(); if (!(path in s)) throw err('not-found'); s[path] = { ...s[path], ...clone(d) }; save(s) },
      async delete() { const s = load(); delete s[path]; save(s) },
      collection: c => colRef(path + '/' + c),
      onSnapshot(f) {
        let last = '\u0000init';
        const run = () => { const s = load(), j = String(JSON.stringify(s[path])); if (j === last) return; last = j; f(snapDoc(path, s)) };
        listeners.add(run); run();
        return () => listeners.delete(run);
      },
    };
  }
  function colRef(path, q = {}) {
    const docs = s => {
      let out = Object.keys(s).filter(k => k.startsWith(path + '/') && !k.slice(path.length + 1).includes('/')).map(k => ({ id: k.split('/').pop(), d: s[k] }));
      if (q.where) { const [f, op, v] = q.where; out = out.filter(o => op === '<' ? o.d[f] < v : op === '>' ? o.d[f] > v : op === '==' ? o.d[f] === v : true) }
      if (q.order) { const [f, dir] = q.order; out.sort((a, b) => ((a.d[f] ?? 0) - (b.d[f] ?? 0)) * (dir === 'desc' ? -1 : 1)) }
      if (q.limit) out = out.slice(0, q.limit);
      return out.map(o => ({ id: o.id, data: () => clone(o.d) }));
    };
    return {
      path,
      doc: id => docRef(path + '/' + id),
      async add(d) { const id = newId(), s = load(); s[path + '/' + id] = clone(d); save(s); return docRef(path + '/' + id) },
      orderBy: (f, dir) => colRef(path, { ...q, order: [f, dir] }),
      limit: k => colRef(path, { ...q, limit: k }),
      where: (f, op, v) => colRef(path, { ...q, where: [f, op, v] }),
      async get() { return { docs: docs(load()) } },
      onSnapshot(f) {
        let last;
        const run = () => { const ds = docs(load()), j = JSON.stringify(ds.map(d => [d.id, d.data()])); if (j === last) return; last = j; f({ docs: ds }) };
        listeners.add(run); run();
        return () => listeners.delete(run);
      },
    };
  }
  const fs = { collection: c => colRef(c) };
  window.firebase = { apps: [], initializeApp() { this.apps.push(1) }, auth: Object.assign(() => auth, { GoogleAuthProvider }), firestore: () => fs };
  /* test helpers */
  window.__mockFs = () => load();
  window.__mockStore = () => {
    const s = load(), out = {};
    for (const [k, v] of Object.entries(s)) {
      const p = k.split('/');
      if (p[0] !== 'users') continue;
      out[p[1]] = out[p[1]] || { log: [] };
      if (p.length === 2) Object.assign(out[p[1]], v);
      else if (p[2] === 'log') out[p[1]].log.push(v);
    }
    return out;
  };
})();
