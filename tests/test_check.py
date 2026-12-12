import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from hip_rr_check.cli import check_bytes, main
from hip_rr_check.hygiene import project_tree_problem


class CheckTests(unittest.TestCase):
    def cases(self, values, expected):
        for value in values:
            with self.subTest(value=value[:100]):
                self.assertEqual(check_bytes(value.encode()), expected)

    def run_main(self, args, stdin=b''):
        return subprocess.run([sys.executable, '-B', '-m', 'hip_rr_check', *args], input=stdin, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def test_clean_with_and_without_prefix(self):
        self.cases(['HIP 2 ABCD AA== rvs.example.', 'hip 2 ABCD AA== rvs.example.', '2 ABCD AA== rvs.example.'], '')

    def test_clean_algorithm_known_and_leading_zeros(self):
        self.cases(['HIP ' + n + ' ABCD AA==' for n in ('1', '2', '3', '4', '004')], '')

    def test_unknown_algorithm_info(self):
        self.cases(['HIP ' + n + ' ABCD AA==' for n in ('0', '000', '5', '255')] + ['5 ABCD AA=='], 'info unknown-algorithm')

    def test_clean_hit_and_key_forms(self):
        self.cases(['HIP 2 AB AA==', 'HIP 2 ' + 'A' * 510 + ' AA=='] + ['HIP 2 ABCD ' + key for key in ('aa==', 'AAA=', 'AAAA', 'AB==', 'AAAA AAAA', 'A' * 87380)], '')

    def test_clean_names_comment_and_escapes(self):
        names = ['.', 'rvs', 'foo.', 'foo.bar.', 'b.example. a.example.', 'a.example. b.example.', 'hip', 'rvs.example. ; ignored', r'rvs\;x', r'foo\.bar', r'foo\.', r'\\.', r'a\046b', r'\000', r'\255', r'\@', '*', r'rvs\032one', 'a' * 1024, 'a' * 1025, ' '.join(['a'] * 64), ' '.join(['a'] * 65)]
        self.cases(['HIP 2 ABCD AA== ' + name for name in names], '')

    def test_clean_space_tab_lf_and_no_newline(self):
        self.cases([' \tHIP 2\tABCD AA== \t' + end for end in ('', '\n')], '')

    def test_bad_type(self):
        self.cases(['FOO 2 ABCD AA==', 'IN HIP 2 ABCD AA==', 'FOO', 'A 2 ABCD AA==', 'A' * 262144], 'error bad-type')

    def test_bad_algorithm(self):
        self.cases(['HIP HIP 2 ABCD AA==', 'HIP RSA ABCD AA==', 'HIP 256 ABCD AA==', 'HIP 0256 ABCD AA==', 'HIP +2 ABCD AA==', 'HIP 999 ABCD AA==', 'HIP2 2 ABCD AA=='], 'error bad-algorithm')

    def test_bad_hit(self):
        self.cases(['HIP 2 ' + hit + ' AA==' for hit in ('ABC', 'abcd', 'AbCD', 'ABCDG', 'A' * 511, 'A' * 512)], 'error bad-hit')

    def test_bad_key_and_size(self):
        self.cases(['HIP 2 ABCD ' + key for key in ('A===', '====', 'A', 'AA ==', 'AA==.', 'A' * 87384, 'AA=A')], 'error bad-key')

    def test_bad_rvs(self):
        self.cases(['HIP 2 ABCD AA== ' + name for name in ('@', '@.', 'foo.@.bar', 'foo..', '.foo', r'\\..', r'\\.@', 'rvs\\', r'rvs\46', r'\999')], 'error bad-rvs')

    def test_later_error_hides_info(self):
        self.cases(['HIP 5 ABCD A==='], 'error bad-key')
        self.cases(['HIP 5 abcd AA=='], 'error bad-hit')
        self.cases(['HIP 5 ABCD AA== @'], 'error bad-rvs')

    def test_bad_shape_missing_and_parens(self):
        self.cases(['', '\n', '\r\n', 'HIP', 'HIP 2 ABCD', 'HIP 2 AB;CD AA==', 'HIP 2 ABCD AA==\nfoo', '(', ')', 'HIP 2 ABCD AA== ; (note)', '1' * 262144], 'error bad-shape')

    def test_bad_shape_allowlist(self):
        self.cases(['HIP 2 ABCD AA==\r\n', 'HIP\v2 ABCD AA==', '\ufeffHIP 2 ABCD AA==', 'é', '\x7f'], 'error bad-shape')

    def test_too_long_beats_nul(self):
        self.assertEqual(check_bytes(b'\x00' + b'A' * 262144), 'error too-long')

    def test_bad_encoding_nul_and_non_utf8(self):
        for data in (b'\x00', b'\xff'):
            self.assertEqual(check_bytes(data), 'error bad-encoding')

    def test_usage_missing_extra_and_newline(self):
        for args in ([], ['one', 'two\nthree']):
            result = self.run_main(args)
            self.assertEqual((result.returncode, result.stdout, result.stderr), (2, b'', b'usage\n'))

    def test_unreadable_missing_directory_and_dash_h(self):
        for path in ('missing-path', '.', '-h', '--help', 'missing\npath'):
            result = self.run_main([path])
            self.assertEqual((result.returncode, result.stdout, result.stderr), (2, b'', b'unreadable\n'))
        for target in ('os.open', 'os.read'):
            with self.subTest(target=target), mock.patch('sys.argv', ['cmd', 'samples/clean.txt']), mock.patch(target, side_effect=OSError), contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(main(), 2)
                self.assertEqual((out.getvalue(), err.getvalue()), ('', 'unreadable\n'))
        with mock.patch('sys.argv', ['cmd', 'samples/clean.txt']), mock.patch('os.close', side_effect=OSError), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(), 0)

    def test_stdin_dash(self):
        for data, code, out in ((b'HIP 2 ABCD AA==\n', 0, b''), (b'HIP 2 abcd AA==\n', 1, b'error bad-hit\n')):
            result = self.run_main(['-'], data)
            self.assertEqual((result.returncode, result.stdout, result.stderr), (code, out, b''))

    def test_marker_absent_from_output(self):
        result = self.run_main(['-'], b'HIP 2 badmarker AA==')
        self.assertEqual((result.returncode, result.stdout, result.stderr), (1, b'error bad-hit\n', b''))

    def test_commands_match_on_samples(self):
        for name in ('clean', 'failing'):
            path = 'samples/' + name + '.txt'
            with open(path, 'rb') as source:
                finding = check_bytes(source.read())
            expected = (finding + '\n').encode() if finding else b''
            for module in ('hip_rr_check', 'hip_rr_check.cli'):
                result = subprocess.run([sys.executable, '-B', '-m', module, path], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                self.assertEqual((result.returncode, result.stdout, result.stderr), (1 if finding.startswith('error ') else 0, expected, b''))

    def test_project_tree_is_clean(self):
        root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
        self.assertIsNone(project_tree_problem(root))

    def test_git_directory_nul_is_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            git_dir = os.path.join(tmp, '.git')
            os.mkdir(git_dir)
            with open(os.path.join(git_dir, 'index'), 'wb') as index:
                index.write(b'\0')
            with open(os.path.join(tmp, 'README.md'), 'w', encoding='utf-8') as readme:
                readme.write('ok\n')
            self.assertIsNone(project_tree_problem(tmp))

    def test_git_file_is_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, '.git'), 'w', encoding='utf-8') as gitfile:
                gitfile.write('gitdir: ../other\n')
            with open(os.path.join(tmp, 'README.md'), 'w', encoding='utf-8') as readme:
                readme.write('ok\n')
            self.assertIsNone(project_tree_problem(tmp))

    def test_project_file_nul_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, 'bad.txt'), 'wb') as bad:
                bad.write(b'a\0b')
            self.assertEqual(project_tree_problem(tmp), 'NUL in: bad.txt')

    def test_git_symlink_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, 'outside')
            os.mkdir(target)
            os.symlink(target, os.path.join(tmp, '.git'), target_is_directory=True)
            self.assertEqual(project_tree_problem(tmp), 'forbidden artifact: .git')


if __name__ == '__main__':
    unittest.main()
