import json, time, urllib.parse, urllib.request

stations = {
 'Adugodi':'Adugodi, Bengaluru','Airport':'HAL Airport, Bengaluru','Ashokanagar':'Ashoka Nagar, Bengaluru',
 'B.Pura':'Byatarayanapura, Bengaluru','Banasawadi':'Banaswadi, Bengaluru','Banashankari':'Banashankari, Bengaluru',
 'Basavanagudi':'Basavanagudi, Bengaluru','Chamarajapet':'Chamarajpet, Bengaluru','Chickpet':'Chickpet, Bengaluru',
 'Chikjala':'Chikkajala, Bengaluru','City Market':'K.R. Market, Bengaluru','Cubbon Park':'Cubbon Park, Bengaluru',
 'Devanahalli':'Devanahalli, Bengaluru','Electronic City':'Electronic City, Bengaluru','F.Town':'Frazer Town, Bengaluru',
 'H.Grounds':'High Grounds, Bengaluru','HSR Layout':'HSR Layout, Bengaluru','Hebbala':'Hebbal, Bengaluru',
 'HuliMavu':'Hulimavu, Bengaluru','Indiranagar':'Indiranagar, Bengaluru','Jalahalli':'Jalahalli, Bengaluru',
 'Jayanagar':'Jayanagar, Bengaluru','K G Halli':'Kadugondanahalli, Bengaluru','K.R.Pura':'K.R. Puram, Bengaluru',
 'K.Swamy Lyt.':'Kumaraswamy Layout, Bengaluru','Kamakshipalya':'Kamakshipalya, Bengaluru','Kengeri':'Kengeri, Bengaluru',
 'Madivala':'Madiwala, Bengaluru','Magadi Road':'Magadi Road, Bengaluru','Malleswaram':'Malleshwaram, Bengaluru',
 'Mico layout':'Mico Layout, Bengaluru','Peenya':'Peenya, Bengaluru','RT Nagar':'R.T. Nagar, Bengaluru',
 'Rajajinagar':'Rajajinagar, Bengaluru','S.S.Nagar':'Sampangi Rama Nagar, Bengaluru','Shivajinagar':'Shivajinagar, Bengaluru',
 'U.Gate':'Ulsoor Gate, Bengaluru','Ulsoor':'Ulsoor, Bengaluru','Upparpet':'Upparpet, Bengaluru',
 'Vijayanagar':'Vijayanagar, Bengaluru','W.Garden':'Wilson Garden, Bengaluru','White Field':'Whitefield, Bengaluru',
 'Y.Pura':'Yeshwanthpur, Bengaluru','Yelahanka':'Yelahanka, Bengaluru',
}
out={}
for name,q in stations.items():
    url='https://nominatim.openstreetmap.org/search?'+urllib.parse.urlencode({'q':q,'format':'json','limit':1})
    req=urllib.request.Request(url, headers={'User-Agent':'RoadLensDashboard/1.0 (research demo)'})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            res=json.load(r)
        if res: out[name]={'lat':round(float(res[0]['lat']),5),'lon':round(float(res[0]['lon']),5),'q':q,'display':res[0]['display_name'][:80]}
        else: out[name]={'lat':None,'lon':None,'q':q}
    except Exception as e:
        out[name]={'lat':None,'lon':None,'q':q,'err':str(e)}
    time.sleep(1.1)
json.dump(out, open('raw/geo/station_coords.json','w'), indent=1)
missing=[k for k,v in out.items() if v['lat'] is None]
print('done', len(out), 'missing:', missing)
