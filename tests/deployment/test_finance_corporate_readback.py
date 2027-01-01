"""Bounded Finance GET readback; HTTP stubs only, no credential or production access."""
import json
import unittest
from unittest.mock import patch
from test_finance_corporate_cutover import d, READBACK

ENV={'Security__FinanceAccessRequired':'true','Security__FinanceAccessToken':'x'*64}
class Response:
    def __init__(self,status,body=b'',length=None):self.status,self.body,self.length=status,body,length
    def getheader(self,_):return self.length
    def read1(self,n):result,self.body=self.body[:n],self.body[n:];return result
class Factory:
    def __init__(self,responses):self.responses,self.calls,self.closed=iter(responses),[],0
    def __call__(self,host,port,timeout):
        assert (host,port)==('127.0.0.1',18080) and 0<timeout<=8
        owner=self
        class Connection:
            sock=None
            def request(self,method,path,headers):owner.calls.append((method,path,headers))
            def getresponse(self):return next(owner.responses)
            def close(self):owner.closed+=1
        return Connection()
class ReadbackTests(unittest.TestCase):
    def invoke(self,responses,env=ENV,expected=READBACK):
        factory=Factory(responses)
        result=d.cutover_authenticated_readback(env,expected,connection_factory=factory)
        return result,factory
    def test_fixed_get_native_identity_and_no_token_in_evidence(self):
        value,f=self.invoke([Response(401),Response(200,json.dumps(READBACK).encode())])
        self.assertEqual(f.closed,2);self.assertEqual(f.calls[0][0],'GET')
        self.assertEqual(f.calls[0][1],'/api/v1/modules/finance/backtests/'+READBACK['runId']+'?eventLimit=1&fillLimit=1')
        self.assertNotIn('Authorization',f.calls[0][2]);self.assertEqual(f.calls[1][2]['Authorization'],'Bearer '+'x'*64)
        self.assertNotIn('x'*64,json.dumps(value))
    def test_access_guard_required(self):
        with self.assertRaisesRegex(d.ReadbackUnknown,'BoundaryRequired'):self.invoke([],{**ENV,'Security__FinanceAccessRequired':'false'})
    def test_missing_401_fails(self):
        with self.assertRaisesRegex(d.ReadbackUnknown,'UnauthenticatedBoundaryFailed'):self.invoke([Response(200)])
    def test_redirect_is_not_followed(self):
        with self.assertRaisesRegex(d.ReadbackUnknown,'AuthenticatedStatusFailed'):self.invoke([Response(401),Response(302)])
    def test_missing_qualified_run_fails(self):
        with self.assertRaisesRegex(d.ReadbackUnknown,'AuthenticatedStatusFailed'):self.invoke([Response(401),Response(404)])
    def test_wrong_native_checksum_fails(self):
        with self.assertRaisesRegex(d.ReadbackUnknown,'NativeIdentityMismatch'):self.invoke([Response(401),Response(200,json.dumps({**READBACK,'checksum':'sha256:'+'c'*64}).encode())])
    def test_oversized_header_fails(self):
        with self.assertRaisesRegex(d.ReadbackUnknown,'ResponseTooLarge'):self.invoke([Response(401),Response(200,length='2097153')])
    def test_oversized_body_fails(self):
        with self.assertRaisesRegex(d.ReadbackUnknown,'ResponseTooLarge'):self.invoke([Response(401),Response(200,b' '*2097153)])
    def test_duplicate_json_identity_fails(self):
        body=('{"runId":"'+READBACK['runId']+'","runId":"'+READBACK['runId']+'","checksum":"'+READBACK['checksum']+'"}').encode()
        with self.assertRaisesRegex(d.ReadbackUnknown,'DuplicateJsonKey'):self.invoke([Response(401),Response(200,body)])
    def test_token_header_injection_fails(self):
        with self.assertRaisesRegex(d.ReadbackUnknown,'TokenInvalid'):self.invoke([],{**ENV,'Security__FinanceAccessToken':'x'*64+'\r\nX: bad'})
    def test_exception_message_cannot_echo_token(self):
        def fail(*a,**kw):raise RuntimeError('token='+'x'*64)
        with self.assertRaisesRegex(d.ReadbackUnknown,'^ReadbackTransport_RuntimeError$'):d.cutover_authenticated_readback(ENV,READBACK,connection_factory=fail)
    def test_deadline_prevents_new_connection(self):
        with patch.object(d.time,'monotonic',side_effect=[0,26]),self.assertRaisesRegex(d.ReadbackUnknown,'DeadlineExceeded'):self.invoke([])
    def test_raw_hex_not_native_checksum(self):
        with self.assertRaisesRegex(d.ReadbackUnknown,'ChecksumInvalid'):self.invoke([],expected={**READBACK,'checksum':'b'*64})
    def test_run_path_injection_fails(self):
        with self.assertRaisesRegex(d.ReadbackUnknown,'RunIdentityInvalid'):self.invoke([],expected={**READBACK,'runId':'../../other'})
