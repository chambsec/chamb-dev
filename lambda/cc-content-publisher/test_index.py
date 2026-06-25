import sys, os
sys.path.insert(0, os.path.dirname(__file__))

# Stub out boto3 calls so the module imports without AWS credentials
import unittest
from unittest.mock import patch, MagicMock

# Patch boto3 before importing index
with patch('boto3.resource'), patch('boto3.client'):
    import index as pub


class TestMakePostCard(unittest.TestCase):
    def test_uses_description_field_when_present(self):
        item = {
            'title': 'My Post',
            'tags': ['builder'],
            'body': 'First paragraph.\n\nSecond paragraph.',
            'description': 'Explicit description here.'
        }
        card = pub.make_post_card(item, 'my-post', '2026-06-23T10:00:00+00:00')
        self.assertIn('Explicit description here.', card)
        self.assertNotIn('First paragraph.', card)

    def test_falls_back_to_body_when_no_description(self):
        item = {
            'title': 'My Post',
            'tags': ['builder'],
            'body': 'First paragraph.\n\nSecond paragraph.',
        }
        card = pub.make_post_card(item, 'my-post', '2026-06-23T10:00:00+00:00')
        self.assertIn('First paragraph.', card)

    def test_card_contains_slug_and_tag(self):
        item = {
            'title': 'My Post',
            'tags': ['builder'],
            'body': 'Body text.',
            'description': 'Short desc.'
        }
        card = pub.make_post_card(item, 'my-post', '2026-06-23T10:00:00+00:00')
        self.assertIn('/writing/my-post/', card)
        self.assertIn('data-tag="builder"', card)
        self.assertIn('Builder', card)

    def test_date_formats_correctly(self):
        item = {'title': 'T', 'tags': ['personal'], 'body': 'b', 'description': 'd'}
        card = pub.make_post_card(item, 'slug', '2026-06-23T10:00:00+00:00')
        self.assertIn('Jun 23, 2026', card)


class TestBuildIndexHtml(unittest.TestCase):
    def test_index_contains_all_cards(self):
        articles = [
            {'title': 'Post A', 'tags': ['personal'], 'slug': 'post-a',
             'publishedAt': '2026-06-23T10:00:00+00:00', 'description': 'Desc A', 'body': ''},
            {'title': 'Post B', 'tags': ['builder'], 'slug': 'post-b',
             'publishedAt': '2026-06-22T10:00:00+00:00', 'description': 'Desc B', 'body': ''},
        ]
        html = pub.build_index_html(articles)
        self.assertIn('/writing/post-a/', html)
        self.assertIn('/writing/post-b/', html)
        self.assertIn('2 posts', html)

    def test_index_sorted_newest_first(self):
        articles = [
            {'title': 'Old', 'tags': ['personal'], 'slug': 'old',
             'publishedAt': '2026-06-01T10:00:00+00:00', 'description': 'd', 'body': ''},
            {'title': 'New', 'tags': ['builder'], 'slug': 'new',
             'publishedAt': '2026-06-23T10:00:00+00:00', 'description': 'd', 'body': ''},
        ]
        html = pub.build_index_html(articles)
        self.assertLess(html.index('/writing/new/'), html.index('/writing/old/'))

    def test_index_singular_post_count(self):
        articles = [
            {'title': 'Solo', 'tags': ['personal'], 'slug': 'solo',
             'publishedAt': '2026-06-23T10:00:00+00:00', 'description': 'd', 'body': ''},
        ]
        html = pub.build_index_html(articles)
        self.assertIn('1 post', html)
        self.assertNotIn('1 posts', html)

    def test_zero_posts(self):
        html = pub.build_index_html([])
        self.assertIn('0 posts', html)


class TestDeleteContentInvalidatesIndex(unittest.TestCase):

    def _run_delete(self, slug='my-post'):
        mock_cf = MagicMock()
        with patch.object(pub, 'cf', mock_cf), \
             patch.object(pub, 's3c', MagicMock()), \
             patch.object(pub, 'remove_from_index_table', MagicMock()), \
             patch.object(pub, 'invoke_index_generator', MagicMock()), \
             patch.object(pub, 'github_delete_file', MagicMock()):
            pub.delete_content(
                {'action': 'delete', 'slug': slug, 'title': 'Test Post', 'contentId': 'abc-123'},
                'fake-github-token'
            )
        return mock_cf

    def test_delete_invalidates_writing_index_path(self):
        """delete_content must invalidate /writing/* to flush the index page cache."""
        mock_cf = self._run_delete()
        all_paths = [
            c[1]['InvalidationBatch']['Paths']['Items'][0]
            for c in mock_cf.create_invalidation.call_args_list
        ]
        self.assertIn('/writing/*', all_paths)

    def test_delete_also_invalidates_article_path(self):
        """delete_content must still invalidate /writing/{slug}/* for the article page."""
        mock_cf = self._run_delete(slug='hello-world')
        all_paths = [
            c[1]['InvalidationBatch']['Paths']['Items'][0]
            for c in mock_cf.create_invalidation.call_args_list
        ]
        self.assertIn('/writing/hello-world/*', all_paths)

    def test_delete_invokes_index_generator(self):
        """delete_content must still call invoke_index_generator."""
        mock_gen = MagicMock()
        with patch.object(pub, 'cf', MagicMock()), \
             patch.object(pub, 's3c', MagicMock()), \
             patch.object(pub, 'remove_from_index_table', MagicMock()), \
             patch.object(pub, 'invoke_index_generator', mock_gen), \
             patch.object(pub, 'github_delete_file', MagicMock()):
            pub.delete_content(
                {'slug': 'some-post', 'title': 'Some Post', 'contentId': 'xyz'},
                'fake-token'
            )
        mock_gen.assert_called_once()

    def test_delete_invalidates_index_even_when_generator_raises(self):
        """CloudFront /writing/* must be invalidated even if invoke_index_generator raises."""
        mock_cf = MagicMock()
        with patch.object(pub, 'cf', mock_cf), \
             patch.object(pub, 's3c', MagicMock()), \
             patch.object(pub, 'remove_from_index_table', MagicMock()), \
             patch.object(pub, 'invoke_index_generator', side_effect=Exception('Lambda timeout')), \
             patch.object(pub, 'github_delete_file', MagicMock()):
            pub.delete_content(
                {'slug': 'error-post', 'title': 'Error Post', 'contentId': 'err-123'},
                'fake-token'
            )
        all_paths = [
            c[1]['InvalidationBatch']['Paths']['Items'][0]
            for c in mock_cf.create_invalidation.call_args_list
        ]
        self.assertIn('/writing/*', all_paths)


if __name__ == '__main__':
    unittest.main()
