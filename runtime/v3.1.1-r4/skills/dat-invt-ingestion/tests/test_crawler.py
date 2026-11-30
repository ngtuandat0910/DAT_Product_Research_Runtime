import sys, pathlib, unittest
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'scripts'))
import invt_crawler as c
class TestCrawler(unittest.TestCase):
 def test_relative(self):self.assertEqual(c.discover('<a href="/products/gd200a-21">x</a>',c.SEEDS[0])[0]['kind'],'PRODUCT_PAGE')
 def test_pdf(self):self.assertEqual(c.discover('<a href="/uploads/a.PDF">x</a>',c.SEEDS[0])[0]['kind'],'PDF_LINK')
 def test_duplicate(self):self.assertEqual(len(c.discover('<a href="/uploads/a.pdf">1</a><a href="/uploads/a.pdf#x">2</a>',c.SEEDS[0])),1)
 def test_external(self):self.assertEqual(c.discover('<a href="https://evil.test/a.pdf">x</a>',c.SEEDS[0]),[])
 def test_spoof(self):self.assertFalse(c.safe('https://www.invt.com.evil.test/a.pdf'))
 def test_credentials(self):self.assertFalse(c.safe('https://user:pass@www.invt.com/a.pdf'))
 def test_query(self):self.assertFalse(c.safe('https://www.invt.com/a.pdf?token=x'))
 def test_http(self):self.assertFalse(c.safe('http://www.invt.com/a.pdf'))
 def test_port(self):self.assertFalse(c.safe('https://www.invt.com:8080/a.pdf'))
 def test_javascript(self):self.assertEqual(c.discover('<a href="javascript:alert(1)">x</a>',c.SEEDS[0]),[])
 def test_pagination(self):self.assertEqual(c.discover('<a href="/download/p/2">x</a>',c.SEEDS[0])[0]['kind'],'LIST_PAGE')
 def test_no_verification(self):self.assertEqual(c.discover('<a href="/uploads/a.pdf">x</a>',c.SEEDS[0])[0]['technical_review'],'NOT_REVIEWED')
 def test_limit(self):
  with self.assertRaises(ValueError):c.crawl(c.SEEDS,101)
 def test_delay(self):
  with self.assertRaises(ValueError):c.crawl(c.SEEDS,1,0)
 @patch('invt_crawler.time.sleep')
 @patch('invt_crawler.read_url',return_value='User-agent: *\nDisallow: /')
 def test_robots_denied(self,read,sleep):
  r=c.crawl(c.SEEDS,1);self.assertEqual(len(r['errors']),1);self.assertEqual(read.call_count,1)
 @patch('invt_crawler.time.sleep')
 @patch('invt_crawler.read_url',side_effect=OSError('network down'))
 def test_network(self,read,sleep):self.assertEqual(c.crawl(c.SEEDS,1)['coverage'],'PARTIAL')
 @patch('invt_crawler.time.sleep')
 @patch('invt_crawler.read_url',side_effect=['User-agent: *\nAllow: /','<a href="/uploads/a.pdf">x</a>'])
 def test_mock_crawl(self,read,sleep):
  r=c.crawl(c.SEEDS,1);self.assertEqual(len(r['links']),1);self.assertEqual(read.call_count,2)
 def test_live_pagination_shape(self):self.assertEqual(c.discover('<a href="/download/p/2.html">2</a>',c.SEEDS[0])[0]['kind'],'LIST_PAGE')
 def test_group_pagination(self):self.assertEqual(c.discover('<a href="/low-voltage-drives/p/3.html">3</a>',c.SEEDS[0])[0]['kind'],'LIST_PAGE')
 @patch('invt_crawler.time.sleep')
 @patch('invt_crawler.read_url',return_value='<html>not robots</html>')
 def test_invalid_robots(self,read,sleep):
  r=c.crawl(c.SEEDS,1);self.assertEqual(len(r['errors']),1);self.assertEqual(read.call_count,1)
 @patch('invt_crawler.time.sleep')
 @patch('invt_crawler.read_url',side_effect=c.req.HTTPError('https://www.invt.com/robots.txt',429,'rate limited',{},None))
 def test_stop_rate_limit(self,read,sleep):
  r=c.crawl(c.SEEDS,5);self.assertEqual(r['pages_attempted'],1);self.assertEqual(read.call_count,1)
if __name__=='__main__':unittest.main(verbosity=2)
