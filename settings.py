from requests.auth import HTTPBasicAuth

### EDIT these fields 
MP_POOL = 4 # use multiprocess to speed up. Too high of a pool can hurt performance. 
DELETE_ALL = True # DELETE ALL posts and media files before uploading.
DELETE_FORCE = True # ***FORCE*** delete when deleting, no need to empty bin. 
FIX_LINKS = True # Redirect tistory links to WP. 

SERVER_IP = '10.0.0.1'
WP_URL = f'http://{SERVER_IP}/wordpress' # URL to WP, may need to omit /wordpress. 
TISTORY_NAME = 'test'

with open('api_key.txt', 'r') as f:
    for line in f.readlines():
        if line.startswith('#'):
            continue
        USERNAME, PASSWORD = line.split(':')
        break

FILES_PATH = 'data' # point to tistory backup directory
###


API_POSTS = f'{WP_URL}/wp-json/wp/v2/posts'
API_MEDIA = f'{WP_URL}/wp-json/wp/v2/media'
AUTH = HTTPBasicAuth(USERNAME, PASSWORD)