// Change only the snap's private Silo tree, with services stopped by snapd.
// Confined root has CAP_CHOWN, but not DAC_OVERRIDE: take ownership of each
// directory before reading it. Hand directories back last during rollback.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const [target, daemonText] = process.argv.slice(2);
if (process.getuid() !== 0 || !['root', '_daemon_'].includes(target) ||
    !/^[1-9][0-9]*$/.test(daemonText || '') || !process.env.SNAP_COMMON) {
  throw new Error('Run through the snap migration/rollback command as root');
}
const daemon = Number(daemonText);
const tree = path.join(process.env.SNAP_COMMON, 'silo');
const initial = fs.lstatSync(tree);
if (!initial.isDirectory() || initial.isSymbolicLink()) {
  throw new Error('Refusing symlinked or non-directory Silo data');
}
function transfer(name, uid, recovering = false) {
  const stat = fs.lstatSync(name);
  // Media symlinks must never cause ownership changes outside the private tree.
  if (stat.isSymbolicLink()) return;
  if (stat.dev !== initial.dev || ![0, daemon].includes(stat.uid)) {
    throw new Error(`Unexpected filesystem or owner in Silo data: ${name}`);
  }
  if (!stat.isDirectory() && !stat.isFile()) {
    throw new Error(`Unexpected special file in Silo data: ${name}`);
  }
  if (stat.isFile() && stat.nlink !== 1) {
    throw new Error(`Refusing hard-linked Silo file: ${name}`);
  }
  fs.chownSync(name, 0, 0);
  if (stat.isDirectory()) {
    fs.chmodSync(name, name === tree ? 0o700 : (stat.mode & 0o777) | 0o700);
    for (const child of fs.readdirSync(name)) {
      try {
        transfer(path.join(name, child), uid, recovering);
      } catch (error) {
        if (!recovering) throw error;
        console.error(`Skipped during ownership recovery: ${error.message}`);
      }
    }
  }
  if (uid !== 0) fs.chownSync(name, uid, 0);
}
try {
  transfer(tree, target === 'root' ? 0 : daemon);
} catch (error) {
  // A failed post-refresh hook can revert to the old snap. Restore its identity
  // where possible; never delete data or silently claim migration succeeded.
  try {
    transfer(tree, target === 'root' ? daemon : 0, true);
  } catch (rollbackError) {
    console.error(`Ownership recovery also failed: ${rollbackError.message}`);
  }
  throw error;
}
