import os
import requests
import time
import datetime
from flask import Flask, render_template, request, redirect, url_for
from werkzeug.utils import secure_filename
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.secret_key = os.urandom(24) 

TWITCH_CLIENT_ID = os.getenv("TWITCH_CLIENT_ID")
TWITCH_CLIENT_SECRET = os.getenv("TWITCH_CLIENT_SECRET")

UPLOAD_FOLDER = os.path.join('static', 'uploads')
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True) 

# --- Temporary Mock Database ---
current_user = {
    "username": "Khushan45",
    "bio": "Content creator, live streamer, and hardcore gamer.",
    "avatar": "https://api.dicebear.com/7.x/avataaars/svg?seed=Khushan45"
}

tracked_games = [
    {"name": "GTA Online", "cover_url": "https://images.igdb.com/igdb/image/upload/t_cover_big/co2l0o.jpg", "status": "Playing", "user_score": 8},
    {"name": "Detroit: Become Human", "cover_url": "https://images.igdb.com/igdb/image/upload/t_cover_big/co1y4b.jpg", "status": "Completed", "user_score": 9}
]

def get_igdb_token():
    auth_url = f"https://id.twitch.tv/oauth2/token?client_id={TWITCH_CLIENT_ID}&client_secret={TWITCH_CLIENT_SECRET}&grant_type=client_credentials"
    response = requests.post(auth_url)
    if response.status_code == 200:
        return response.json().get("access_token")
    return None

@app.route('/')
def index():
    token = get_igdb_token()
    games = []
    new_releases = []
    
    if token:
        headers = {'Client-ID': TWITCH_CLIENT_ID, 'Authorization': f'Bearer {token}'}
        current_time = int(time.time())
        one_month_ago = current_time - (30 * 24 * 60 * 60)

        # Fetch Highly Rated Games
        query_top = 'fields id, name, rating, cover.image_id; where rating > 85 & rating_count > 400; sort rating desc; limit 12;'
        res_top = requests.post('https://api.igdb.com/v4/games', headers=headers, data=query_top)
        if res_top.status_code == 200:
            games = res_top.json()
            for g in games:
                if 'rating' in g: g['rating'] = round(g['rating'])
                if 'cover' in g and 'image_id' in g['cover']:
                    g['cover_url'] = f"https://images.igdb.com/igdb/image/upload/t_cover_big/{g['cover']['image_id']}.jpg"
                else: g['cover_url'] = None

        # Fetch Brand New Releases (Last 30 Days)
        query_new = f'fields id, name, cover.image_id, first_release_date; where first_release_date < {current_time} & first_release_date > {one_month_ago} & cover != null; sort first_release_date desc; limit 6;'
        res_new = requests.post('https://api.igdb.com/v4/games', headers=headers, data=query_new)
        if res_new.status_code == 200:
            new_releases = res_new.json()
            for g in new_releases:
                if 'cover' in g and 'image_id' in g['cover']:
                    g['cover_url'] = f"https://images.igdb.com/igdb/image/upload/t_cover_big/{g['cover']['image_id']}.jpg"
                else: g['cover_url'] = None

    return render_template('index.html', games=games, new_releases=new_releases, current_user=current_user)

@app.route('/search', methods=['GET', 'POST'])
def search():
    if request.method == 'POST':
        search_query = request.form.get('search_query')
        if not search_query: return redirect(url_for('index'))
            
        token = get_igdb_token()
        search_results = []
        if token:
            headers = {'Client-ID': TWITCH_CLIENT_ID, 'Authorization': f'Bearer {token}'}
            query = f'search "{search_query}"; fields id, name, rating, cover.image_id; limit 24;'
            response = requests.post('https://api.igdb.com/v4/games', headers=headers, data=query)
            if response.status_code == 200:
                search_results = response.json()
                for g in search_results:
                    if 'rating' in g: g['rating'] = round(g['rating'])
                    if 'cover' in g and 'image_id' in g['cover']:
                        g['cover_url'] = f"https://images.igdb.com/igdb/image/upload/t_cover_big/{g['cover']['image_id']}.jpg"
                    else: g['cover_url'] = None
                        
        return render_template('index.html', games=search_results, query=search_query, current_user=current_user)
    return redirect(url_for('index'))

@app.route('/game/<int:game_id>')
def game_detail(game_id):
    token = get_igdb_token()
    game_info = None
    if token:
        headers = {'Client-ID': TWITCH_CLIENT_ID, 'Authorization': f'Bearer {token}'}
        query = f'fields id, name, summary, rating, cover.image_id, screenshots.image_id, genres.name, platforms.name; where id = {game_id};'
        response = requests.post('https://api.igdb.com/v4/games', headers=headers, data=query)
        if response.status_code == 200 and len(response.json()) > 0:
            game_info = response.json()[0]
            if 'rating' in game_info: game_info['rating'] = round(game_info['rating'])
            if 'cover' in game_info and 'image_id' in game_info['cover']:
                game_info['cover_url'] = f"https://images.igdb.com/igdb/image/upload/t_1080p/{game_info['cover']['image_id']}.jpg"
            if 'screenshots' in game_info and len(game_info['screenshots']) > 0:
                bg_id = game_info['screenshots'][0]['image_id']
                game_info['bg_url'] = f"https://images.igdb.com/igdb/image/upload/t_1080p/{bg_id}.jpg"
            else: game_info['bg_url'] = None

    return render_template('game_detail.html', game=game_info, current_user=current_user)

@app.route('/add_game', methods=['POST'])
def add_game():
    game_name = request.form.get('game_name')
    cover_url = request.form.get('cover_url') 
    if game_name and not any(g['name'] == game_name for g in tracked_games):
        tracked_games.append({
            "name": game_name, "cover_url": cover_url, 
            "status": "Plan to Play", "user_score": "-"
        })
    return redirect(request.referrer or url_for('index'))

@app.route('/update_status', methods=['POST'])
def update_status():
    game_name = request.form.get('game_name')
    new_status = request.form.get('status')
    for game in tracked_games:
        if game['name'] == game_name:
            game['status'] = new_status
            break
    return redirect(url_for('mylist'))

@app.route('/remove_game', methods=['POST'])
def remove_game():
    game_name = request.form.get('game_name')
    global tracked_games
    tracked_games = [g for g in tracked_games if g['name'] != game_name]
    return redirect(url_for('mylist'))

@app.route('/mylist')
def mylist():
    return render_template('mylist.html', user_games=tracked_games, current_user=current_user)

@app.route('/calendar')
def release_calendar():
    token = get_igdb_token()
    upcoming_games = []
    if token:
        headers = {'Client-ID': TWITCH_CLIENT_ID, 'Authorization': f'Bearer {token}'}
        current_time = int(time.time())
        query = f'fields id, name, cover.image_id, first_release_date; where first_release_date > {current_time} & cover != null; sort first_release_date asc; limit 24;'
        response = requests.post('https://api.igdb.com/v4/games', headers=headers, data=query)
        if response.status_code == 200:
            upcoming_games = response.json()
            for g in upcoming_games:
                if 'cover' in g and 'image_id' in g['cover']:
                    g['cover_url'] = f"https://images.igdb.com/igdb/image/upload/t_cover_big/{g['cover']['image_id']}.jpg"
                else: g['cover_url'] = None
                if 'first_release_date' in g:
                    g['release_date_str'] = datetime.datetime.fromtimestamp(g['first_release_date']).strftime('%B %d, %Y')

    return render_template('calendar.html', games=upcoming_games, current_user=current_user)

# --- NEW ROUTE: CRITIC RANKINGS (METACRITIC STYLE) ---
# --- NEW ROUTE: CRITIC RANKINGS (METACRITIC STYLE) ---
@app.route('/rankings')
def rankings():
    token = get_igdb_token()
    ranked_games = []
    if token:
        headers = {'Client-ID': TWITCH_CLIENT_ID, 'Authorization': f'Bearer {token}'}
        
        # THE FIX: We now query 'aggregated_rating' instead of 'critic_rating'
        query = 'fields id, name, aggregated_rating, cover.image_id; where aggregated_rating != null & aggregated_rating_count > 4; sort aggregated_rating desc; limit 25;'
        response = requests.post('https://api.igdb.com/v4/games', headers=headers, data=query)
        
        if response.status_code == 200:
            ranked_games = response.json()
            for g in ranked_games:
                # We map 'aggregated_rating' to 'critic_rating' so your HTML template still works perfectly
                if 'aggregated_rating' in g: 
                    g['critic_rating'] = round(g['aggregated_rating'])
                
                if 'cover' in g and 'image_id' in g['cover']:
                    g['cover_url'] = f"https://images.igdb.com/igdb/image/upload/t_cover_big/{g['cover']['image_id']}.jpg"
                else: 
                    g['cover_url'] = None

    return render_template('rankings.html', games=ranked_games, current_user=current_user)
@app.route('/profile', methods=['GET', 'POST'])
def profile():
    global current_user
    if request.method == 'POST':
        if 'username' in request.form: current_user['username'] = request.form.get('username')
        if 'bio' in request.form: current_user['bio'] = request.form.get('bio')
        if 'profile_picture' in request.files:
            file = request.files['profile_picture']
            if file and file.filename != '':
                filename = secure_filename(file.filename)
                file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                file.save(file_path)
                current_user['avatar'] = url_for('static', filename=f'uploads/{filename}')
        return redirect(url_for('profile'))
    return render_template('profile.html', user=current_user, current_user=current_user)

if __name__ == '__main__':
    app.run(debug=True, port=5000)