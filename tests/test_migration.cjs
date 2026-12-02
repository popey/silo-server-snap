// Model CAP_CHOWN without DAC_OVERRIDE; the LXD check also uses real files.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const test = require('node:test');
const code = fs.readFileSync(path.join(__dirname, '../snap/local/lib/migrate-silo-data.cjs'), 'utf8');
function fixture() {
  const files = {
    '/data': {uid: 0, mode: 0o700, kind: 'dir'},
    '/data/silo': {uid: 584792, mode: 0o700, kind: 'dir'},
    '/data/silo/nested': {uid: 584792, mode: 0o700, kind: 'dir'},
    '/data/silo/nested/art.jpg': {uid: 584792, mode: 0o600, kind: 'file'},
    '/data/silo/media-link': {uid: 584792, mode: 0o777, kind: 'link'},
  };
  let failOnce;
  function accessibleParent(name) {
    for (let p = path.dirname(name); p !== '/'; p = path.dirname(p)) {
      assert.equal(files[p].uid, 0, `Cannot traverse non-root private directory ${p}`);
    }
  }
  const fakeFS = {
    lstatSync(name) {
      accessibleParent(name);
      const item = files[name];
      return {...item, dev: item.dev || 1, nlink: item.nlink || 1,
        isDirectory: () => item.kind === 'dir',
        isSymbolicLink: () => item.kind === 'link',
        isFile: () => item.kind === 'file'};
    },
    chownSync(name, uid, gid) {
      accessibleParent(name);
      if (name === failOnce) { failOnce = undefined; throw new Error('simulated IO failure'); }
      files[name].uid = uid; files[name].gid = gid;
    },
    chmodSync(name, mode) {
      assert.equal(files[name].uid, 0, 'Cannot chmod non-owned file');
      files[name].mode = mode;
    },
    readdirSync(name) {
      assert.equal(files[name].uid, 0, 'Must own directory before reading it');
      return Object.keys(files).filter(p => path.dirname(p) === name).map(p => path.basename(p));
    },
  };
  return {files, fail: name => { failOnce = name; }, run(target) {
    vm.runInNewContext(code, {
      require: name => name === 'node:fs' ? fakeFS : require(name),
      process: {getuid: () => 0, argv: ['node', 'migration', target, '584792'],
        env: {SNAP_COMMON: '/data'}}, console: {error() {}},
    });
  }};
}
test('nested private directories migrate, rerun, and roll back; symlink stays untouched', () => {
  const f = fixture();
  f.run('root'); f.run('root');
  assert.equal(f.files['/data/silo/nested/art.jpg'].uid, 0);
  assert.equal(f.files['/data/silo/nested/art.jpg'].mode, 0o600);
  assert.equal(f.files['/data/silo/media-link'].uid, 584792);
  f.run('_daemon_');
  for (const [name, value] of Object.entries(f.files)) {
    if (name !== '/data') assert.equal(value.uid, 584792);
  }
});
test('partial failure restores the old identity including parent directories', () => {
  const f = fixture(); f.fail('/data/silo/nested/art.jpg');
  assert.throws(() => f.run('root'), /simulated IO failure/);
  assert.equal(f.files['/data/silo'].uid, 584792);
  assert.equal(f.files['/data/silo/nested'].uid, 584792);
  f.run('root');
  assert.equal(f.files['/data/silo/nested/art.jpg'].uid, 0);
});
for (const [label, change, message] of [
  ['hard link', {nlink: 2}, /hard-linked/],
  ['foreign owner', {uid: 1000}, /Unexpected filesystem or owner/],
  ['different filesystem', {dev: 2}, /Unexpected filesystem or owner/],
]) {
  test(`rejects ${label} and restores traversed directories`, () => {
    const f = fixture();
    Object.assign(f.files['/data/silo/nested/art.jpg'], change);
    assert.throws(() => f.run('root'), message);
    assert.equal(f.files['/data/silo'].uid, 584792);
    assert.equal(f.files['/data/silo/nested'].uid, 584792);
  });
}
test('refuses a symlink at the tree root', () => {
  const f = fixture(); f.files['/data/silo'].kind = 'link';
  assert.throws(() => f.run('root'), /Refusing symlinked/);
});
