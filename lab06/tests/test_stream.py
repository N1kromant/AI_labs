import json,sys,unittest
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from providers import ask_local
class Response:
 def __enter__(self):return self
 def __exit__(self,*args):pass
 def raise_for_status(self):pass
 def iter_lines(self,**kwargs):
  for row in [{'id':'fixture','choices':[{'delta':{'reasoning_content':'r'}}]},{'choices':[{'delta':{'content':'ОК'}}]},{'choices':[{'delta':{},'finish_reason':'stop'}]},{'choices':[],'usage':{'prompt_tokens':5,'completion_tokens':4,'completion_tokens_details':{'reasoning_tokens':2}}}]:yield b'data: '+json.dumps(row).encode()
  yield b'data: [DONE]'
class StreamTests(unittest.TestCase):
 def test_reasoning_is_not_visible_ttft(self):
  with patch('providers.requests.post',return_value=Response()),patch('providers.time.perf_counter',side_effect=[0,1,2,4]):r=ask_local('fixture')
  self.assertEqual(r['answer'],'ОК');self.assertEqual(r['first_event_s'],1);self.assertEqual(r['ttft_s'],2);self.assertEqual(r['latency_s'],4);self.assertEqual(r['tokens_per_s'],1);self.assertEqual(r['finish_reason'],'stop')
if __name__=='__main__':unittest.main()
