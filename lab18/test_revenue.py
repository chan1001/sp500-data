from revenue import D,revenue
def test_bridge():
    old,new='SalesRevenueNet','Revenues'
    def fact(y,tag,v,m='12-31'):
        return dict(start=f'{y}-01-01',end=f'{y}-{m}',filed=f'{y+1}-02-01',accn='test',tag=tag,v=v,cik='1',unit='USD',basis='A')
    a,b=fact(2017,new,30),fact(2016,old,20)
    p=dict(cik='1',basis='A',scope_note='synthetic',accession='test',filed='2018-02-01',annual=[b,dict(b,tag=new)],interim=[fact(2016,t,10,'06-30') for t in (old,new)])
    assert revenue([a,b],D('2018-03-01'),p)[:2]==(30,20)
    for bad in [None,dict(p,filed='2018-03-01'),dict(p,annual=[b,dict(b,tag=new,v=21)]),dict(p,cik='2')]:
        try:revenue([a,b],D('2018-03-01'),bad)
        except ValueError:continue
        raise AssertionError
    print('5 revenue tests passed')
test_bridge()