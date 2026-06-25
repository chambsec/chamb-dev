import sys, os
sys.path.insert(0, os.path.dirname(__file__))

import unittest
from unittest.mock import patch, MagicMock, call
import urllib.error

with patch('boto3.resource'), patch('boto3.client'):
    import index as gen


def _mock_db_empty():
    mock_db = MagicMock()
    mock_db.Table.return_value.scan.return_value = {'Items': []}
    return mock_db


def _mock_sm():
    mock = MagicMock()
    mock.get_secret_value.return_value = {'SecretString': '{"token": "test-token"}'}
    return mock


class TestHandlerCloudfrontAlwaysRuns(unittest.TestCase):

    def test_cloudfront_invalidated_when_github_put_fails(self):
        """CloudFront /writing/* must be invalidated even when GitHub PUT raises 422."""
        mock_cf = MagicMock()
        http_err = urllib.error.HTTPError(
            url='https://api.github.com/',
            code=422,
            msg='sha does not match',
            hdrs=None,
            fp=None,
        )
        with patch.object(gen, 'db', _mock_db_empty()), \
             patch.object(gen, 's3c', MagicMock()), \
             patch.object(gen, 'cf', mock_cf), \
             patch.object(gen, 'sm', _mock_sm()), \
             patch.object(gen, '_github_put', side_effect=http_err):
            result = gen.handler({}, None)

        mock_cf.create_invalidation.assert_called_once()
        paths = mock_cf.create_invalidation.call_args[1]['InvalidationBatch']['Paths']['Items']
        self.assertIn('/writing/*', paths)
        self.assertTrue(result.get('ok'))

    def test_cloudfront_invalidated_when_github_put_succeeds(self):
        """CloudFront /writing/* must also be invalidated on the happy path."""
        mock_cf = MagicMock()
        with patch.object(gen, 'db', _mock_db_empty()), \
             patch.object(gen, 's3c', MagicMock()), \
             patch.object(gen, 'cf', mock_cf), \
             patch.object(gen, 'sm', _mock_sm()), \
             patch.object(gen, '_github_put', return_value='abc123sha'):
            result = gen.handler({}, None)

        mock_cf.create_invalidation.assert_called_once()
        paths = mock_cf.create_invalidation.call_args[1]['InvalidationBatch']['Paths']['Items']
        self.assertIn('/writing/*', paths)
        self.assertTrue(result.get('ok'))

    def test_s3_write_happens_before_cloudfront(self):
        """S3 put_object must be called before CloudFront invalidation."""
        call_order = []
        mock_s3 = MagicMock()
        mock_s3.put_object.side_effect = lambda **kw: call_order.append('s3')
        mock_cf = MagicMock()
        mock_cf.create_invalidation.side_effect = lambda **kw: call_order.append('cf')
        with patch.object(gen, 'db', _mock_db_empty()), \
             patch.object(gen, 's3c', mock_s3), \
             patch.object(gen, 'cf', mock_cf), \
             patch.object(gen, 'sm', _mock_sm()), \
             patch.object(gen, '_github_put', return_value='sha'):
            gen.handler({}, None)

        self.assertLess(call_order.index('s3'), call_order.index('cf'))


if __name__ == '__main__':
    unittest.main()
