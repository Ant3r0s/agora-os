"""Conectores. Solo los invoca el diálogo de revisión tras la aprobación."""
import re,time,requests
from urllib.parse import urlparse
class Network:
    def __init__(self):
        self.s=requests.Session()
        self.s.trust_env=False
    def call(self,method,url,**kw):
        r=self.s.request(method,url,allow_redirects=False,timeout=(6,28),**kw)
        if not 200<=r.status_code<300:raise ValueError('Respuesta HTTP '+str(r.status_code))
        return r

def publish(net,owner,token,caption,jpg,cloud='',preset='',client=None):
    if not caption.strip() or len(caption)>2200 or not jpg.startswith(b'\xff\xd8'):raise ValueError('Contenido no válido.')
    api=client or Network()
    h={'Authorization':'Bearer '+token}
    if net=='LinkedIn':
        if not re.fullmatch('[a-zA-Z0-9_-]+',owner):raise ValueError('Identificador no válido.')
        h['X-Restli-Protocol-Version']='2.0.0'
        person='urn:li:person:'+owner
        base='https://api.linkedin.com/v2/'
        request={'owner':person,'recipes':['urn:li:digitalmediaRecipe:feedshare-image'],'serviceRelationships':[{'relationshipType':'OWNER','identifier':'urn:li:userGeneratedContent'}]}
        value=api.call('POST',base+'assets?action=registerUpload',headers=h,json={'registerUploadRequest':request}).json()['value']
        url=value['uploadMechanism']['com.linkedin.digitalmedia.uploading.MediaUploadHttpRequest']['uploadUrl']
        if not url.startswith('https://api.linkedin.com/mediaUpload/'):raise ValueError('Destino de archivo inesperado.')
        api.call('PUT',url,headers={**h,'Content-Type':'image/jpeg'},data=jpg)
        content={'shareCommentary':{'text':caption},'shareMediaCategory':'IMAGE','media':[{'status':'READY','media':value['asset']}]}
        post={'author':person,'lifecycleState':'PUBLISHED','specificContent':{'com.linkedin.ugc.ShareContent':content},'visibility':{'com.linkedin.ugc.MemberNetworkVisibility':'PUBLIC'}}
        r=api.call('POST',base+'ugcPosts',headers=h,json=post)
        if r.status_code==201 and r.headers.get('x-restli-id'):return r.headers['x-restli-id']
        raise ValueError('Sin identificador confirmado.')
    if net!='Instagram' or not owner.isdecimal() or not all(re.fullmatch('[A-Za-z0-9_-]+',v) for v in (cloud,preset)):raise ValueError('Configuración incompleta.')
    image=api.call('POST',f'https://api.cloudinary.com/v1_1/{cloud}/image/upload',data={'upload_preset':preset},files={'file':('portada.jpg',jpg,'image/jpeg')}).json()['secure_url']
    if not image.startswith('https://res.cloudinary.com/'+cloud+'/'):raise ValueError('Destino de imagen inesperado.')
    base='https://graph.instagram.com/'
    container=api.call('POST',base+owner+'/media',headers=h,data={'image_url':image,'caption':caption}).json()['id']
    if not str(container).isdecimal():raise ValueError('Identificador no válido.')
    for _ in range(10):
        state=api.call('GET',base+str(container),headers=h,params={'fields':'status_code'}).json()['status_code']
        if state=='FINISHED':break
        if state!='IN_PROGRESS':raise ValueError('El contenedor no está listo.')
        time.sleep(4)
    else:raise ValueError('Tiempo agotado.')
    result=api.call('POST',base+owner+'/media_publish',headers=h,data={'creation_id':container}).json()['id']
    if not str(result).isdecimal():raise ValueError('Publicación sin identificar.')
    return str(result)
