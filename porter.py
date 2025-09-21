from dataclasses import asdict
from datetime import datetime
from functools import partial
from multiprocessing import Pool
from pathlib import Path
import re
from typing import Type, TypeVar
from bs4 import BeautifulSoup, element
import requests
from settings import *
from data import Media_JSON, Post_Data, Post_JSON


"""
    No duplicate verification when uploading(post, media), recommended to use this script on empty WP blog.

    PIP modules required: requests bs4  
"""


def wp_upload_image(imageblock:element.Tag, fpath:Path) -> Media_JSON:
    headers = {}
    img_tag = imageblock.find('img')
    src:Path = fpath.parent / 'img' / Path(img_tag.get('src')).name
    with src.open('rb') as img:
        headers['Content-Disposition'] =  f'attachment; filename={src.as_posix()}'

        if (r := requests.post(API_MEDIA, headers=headers, files={'file': img}, auth=AUTH)).status_code != 201:
            raise Exception(f'{r.status_code}: Failed to upload image {src.as_posix()}, {r.json()}')
        data = Media_JSON.from_json(r.json())
        img_tag['src'] = data.source_url
        
        return data
    

def digest(fpath: Path) -> tuple:
    ret = []
    soup = BeautifulSoup(fpath.read_text(), features='html.parser')
    title = soup.find(class_='title-article')
    # category = soup.find('p', class_='category') # WIP
    post_time = soup.find('p', class_='date').text
    post_time = datetime.strptime(post_time, '%Y-%m-%d %H:%M:%S').isoformat() # does tistory use KST? Hmm 
    print(f' adding {title.text}')
    ret.append(f'{title.text} {post_time}')
    body:element.Tag = soup.find('div', class_='contents_style')

    if not body:
        ret.append(f'no body found in {fpath.as_posix()}')
        return

    imageblocks = body.find_all('figure', class_='imageblock') # imageblock class? 

    count = 0
    featured_image = None
    for imageblock in imageblocks:
        try:
            r = wp_upload_image(imageblock, fpath)
            if count == 0:
                featured_image = r.id
            ret.append(f'  new image: {r.source_url}')
            count += 1
        except Exception as e:
            ret.append(e)
        # break
        
    ret.append(f' uploaded {count} images')

    post_data = Post_Data(
        title = title.text, 
        content = f"<!-- wp:html -->{body.decode(formatter='html')}<!-- /wp:html -->", # prevent wp from doing funny stuff 
        date_gmt = post_time,
        featured_media = featured_image,
        categories = [1] # 미분류
    )
    
    r = requests.post(API_POSTS, json=asdict(post_data), auth=AUTH)

    ret.append(f' add {title.text} {'success' if r.status_code == 201 else 'failed'}')
    return (r.status_code, ret, fpath.parent.name, title.text)


T_JSON = TypeVar('T_JSON')
def wp_get_all(cls:Type[T_JSON]) -> list[T_JSON]:
    page = 1
    params = {'per_page': 100} # 100 is max wp accepts
    all_items = []
    api:str = cls.api

    while True:
        params['page'] = page
        r = requests.get(api, params=params, auth=AUTH)
        items = r.json()
        if not items or r.status_code == 400: # End of items
            break

        for item in items:
            all_items.append(cls.from_json(item))
        page += 1
    return all_items


def wp_delete(api, item) -> int:
    r = requests.delete(f'{api}/{item.id}', params={'force': DELETE_FORCE}, auth=AUTH)
    return r.status_code


def wp_get_post(id:str) -> Post_JSON:
    r = requests.get(f'{API_POSTS}/{id}', auth=AUTH)
    return Post_JSON.from_json(r.json())


def main():
    fpath = Path(FILES_PATH)
    if not fpath.exists():
        raise Exception(f'{fpath.as_posix()} doesn\'t exist.')

    if DELETE_ALL:
        ### delete all existing media and posts ### 
        print('deleting all posts and media files')
        medias, posts = wp_get_all(Media_JSON), wp_get_all(Post_JSON)
        delete_media, delete_post = partial(wp_delete, API_MEDIA), partial(wp_delete, API_POSTS)

        with Pool(processes=MP_POOL) as pool:
            post_results, media_results = pool.map(delete_post, posts), pool.map(delete_media, medias)

        if post_results:
            print(f' deleted {len(post_results)} posts')
        if media_results:
            print(f' deleted {len(media_results)} medias')
    
    ### upload posts ### 
    print(f'adding all posts in {fpath.absolute().as_posix()}')
    html_files = [next(path.glob('*.html')) for path in fpath.iterdir() if path.is_dir()]
    with Pool(processes=MP_POOL) as pool:
        digest_results = pool.map(digest, html_files)

    title_to_id = {}
    count = 0
    for code, ret, orig_id, title in digest_results:
        title_to_id[title] = orig_id
        if code != 201:
            for line in ret:
                print(line)
                continue
        count += 1
    print(f'added {count} posts')

    if FIX_LINKS:
        ### fix embedded links to tistory blog ### 
        print('fixing embedded links to tistory')
        id_map = {}
        link_cache = {}
        
        posts = wp_get_all(Post_JSON)
        for post in posts: ### matching by title can be brittle, perhaps find a better way
            id_map[title_to_id[post.title]] = post.id

        def replacer(match): # cache results to minimize api calls 
            id = match.group(1)
            if id in link_cache:
                return link_cache[id] 
            new_link = wp_get_post(id_map[id]).link
            link_cache[id] = new_link
            return new_link
        
        to_update:list[Post_JSON] = []
        for post in posts:
            post.content, cnt = re.subn(fr'https://{TISTORY_NAME}\.tistory\.com/(\d+)', replacer, post.content)
            post.content, cnt2 = re.subn(fr'{TISTORY_NAME}\.tistory\.com', WP_URL[WP_URL.find('//') + 2:], post.content) ### this needs to be double checked
            if cnt or cnt2:
                to_update.append((post, cnt + cnt2))

        count = 0
        count_fixes = 0
        for post, cnt in to_update:
            r = requests.post(f'{API_POSTS}/{post.id}', 
                            json={'content': f"<!-- wp:html -->{post.content}<!-- /wp:html -->" }, auth=AUTH)
            if r.status_code != 200:
                print(f'{post.title} failed to update post to fix links, {r}')
                continue
            count += 1
            count_fixes += cnt
        print(f'fixed {count_fixes} links/descriptions in {count} posts')


if __name__ == '__main__':
    main()