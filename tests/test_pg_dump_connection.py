"""Exercise the compiled helper with real libpq parsing and an owned child fixture."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


class BackupConnectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root = Path(cls.temp.name)
        cls.helper = cls.root / 'pg-dump-connection'
        source = Path(__file__).resolve().parents[1] / 'snap/local/lib/pg-dump-connection.c'
        include = os.environ.get('SILO_LIBPQ_INCLUDE', '/usr/include/postgresql')
        library = os.environ.get('SILO_LIBPQ_LIBRARY', '-lpq')
        subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-I' + include,
                        str(source), library, '-o', str(cls.helper)], check=True)
        child = cls.root / 'usr/lib/postgresql/18/bin/pg_dump'
        child.parent.mkdir(parents=True)
        child.write_text('''#!/usr/bin/python3
import json, os, sys
print(json.dumps({'argv': sys.argv[1:], 'environment': {
    k: v for k, v in os.environ.items() if k.startswith('PG') or k == 'DATABASE_URL'
}}))
''')
        child.chmod(0o700)

    def invoke(self, url):
        env = {k: v for k, v in os.environ.items() if not k.startswith('PG')}
        env.update(SNAP=str(self.root), DATABASE_URL=url, PGHOST='old-bundled-socket',
                   PGUSER='old-user', PGDATABASE='old-database', PGPASSWORD='old-password',
                   PGCONNECT_TIMEOUT='5')
        return subprocess.run([str(self.helper), '--format=custom'], env=env,
                              capture_output=True, text=True, timeout=5)

    def parsed(self, url):
        result = self.invoke(url)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data['argv'], ['--format=custom'])
        self.assertNotIn('DATABASE_URL', data['environment'])
        return data['environment']

    def test_bundled_socket_uri_is_split_into_connection_fields(self):
        env = self.parsed('postgresql://silo@/silo?host=/var/snap/silo-server/common/run/postgresql&sslmode=disable')
        self.assertEqual(env['PGDATABASE'], 'silo')
        self.assertEqual(env['PGHOST'], '/var/snap/silo-server/common/run/postgresql')
        self.assertEqual(env['PGUSER'], 'silo')
        self.assertEqual(env['PGSSLMODE'], 'disable')
        self.assertEqual(env['PGCONNECT_TIMEOUT'], '5')
        self.assertNotIn('PGPASSWORD', env)

    def test_external_credentials_are_decoded_without_entering_arguments(self):
        env = self.parsed('postgresql://fixture:p%40ss%3Aword@db.test:5544/owned%20db?sslmode=require&connect_timeout=7')
        self.assertEqual(env['PGHOST'], 'db.test')
        self.assertEqual(env['PGPORT'], '5544')
        self.assertEqual(env['PGDATABASE'], 'owned db')
        self.assertEqual(env['PGPASSWORD'], 'p@ss:word')
        self.assertEqual(env['PGCONNECT_TIMEOUT'], '7')

    def test_multihost_and_ipv6_use_libpq_semantics(self):
        env = self.parsed('postgresql://fixture:owned@[::1]:5544,db.test:5545/silo')
        self.assertEqual(env['PGHOST'], '::1,db.test')
        self.assertEqual(env['PGPORT'], '5544,5545')

    def test_invalid_uri_does_not_disclose_credentials_or_run_dump(self):
        result = self.invoke('postgresql://fixture:private-fixture@db.test/silo?unknown_option=bad')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, '')
        self.assertNotIn('private-fixture', result.stderr)

    def test_unrepresentable_option_fails_explicitly(self):
        result = self.invoke('postgresql://fixture:owned@db.test/silo?fallback_application_name=fixture')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, '')
        self.assertIn('fallback_application_name', result.stderr)


if __name__ == '__main__':
    unittest.main()
