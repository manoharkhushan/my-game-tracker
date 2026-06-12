import os
import requests
from flask import Flask, render_template, request, redirect, url_for
from werkzeug.utils import secure_filename
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.secret_key = os.urandom(24) 

TWITCH_CLIENT_ID = os.getenv("TWITCH_CLIENT_ID")
TWITCH_CLIENT_SECRET = os.getenv("TWITCH_CLIENT_SECRET")

# --- File Upload Configuration ---
UPLOAD_FOLDER = os.path.join('static', 'uploads')
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
# Automatically creates an 'uploads' folder inside 'static' if it doesn't exist
os.makedirs(UPLOAD_FOLDER, exist_ok=True) 

# --- Temporary Mock User Data ---
current_user = {
    "username": "Khushan45",
    "bio": "Content creator, live streamer, and hardcore gamer.",
    "avatar": "https://api.dicebear.com/7.x/avataaars/svg?seed=Khushan45"
}
# --------------------------------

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
    
    if token:
        headers = {'Client-ID': TWITCH_CLIENT_ID, 'Authorization': f'Bearer {token}'}
        query = 'fields id, name, rating, cover.image_id; where rating > 85 & rating_count > 400; sort rating desc; limit 12;'
        response = requests.post('https://api.igdb.com/v4/games', headers=headers, data=query)
        
        if response.status_code == 200:
            games = response.json()
            for g in games:
                if 'rating' in g:
                    g['rating'] = round(g['rating'])
                if 'cover' in g and 'image_id' in g['cover']:
                    g['cover_url'] = f"https://images.igdb.com/igdb/image/upload/t_cover_big/{g['cover']['image_id']}.jpg"
                else:
                    g['cover_url'] = None

    return render_template('index.html', games=games)

@app.route('/search', methods=['GET', 'POST'])
def search():
    if request.method == 'POST':
        search_query = request.form.get('search_query')
        if not search_query:
            return redirect(url_for('index'))
            
        token = get_igdb_token()
        search_results = []
        
        if token:
            headers = {'Client-ID': TWITCH_CLIENT_ID, 'Authorization': f'Bearer {token}'}
            query = f'search "{search_query}"; fields id, name, rating, cover.image_id; limit 24;'
            response = requests.post('https://api.igdb.com/v4/games', headers=headers, data=query)
            
            if response.status_code == 200:
                search_results = response.json()
                for g in search_results:
                    if 'rating' in g:
                        g['rating'] = round(g['rating'])
                    if 'cover' in g and 'image_id' in g['cover']:
                        g['cover_url'] = f"https://images.igdb.com/igdb/image/upload/t_cover_big/{g['cover']['image_id']}.jpg"
                    else:
                        g['cover_url'] = None
                        
        return render_template('index.html', games=search_results, query=search_query)
        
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
            if 'rating' in game_info:
                game_info['rating'] = round(game_info['rating'])
                
            # THE FIX: Changed 't_cover_1080p' to 't_1080p' so IGDB understands the request
            if 'cover' in game_info and 'image_id' in game_info['cover']:
                game_info['cover_url'] = f"https://images.igdb.com/igdb/image/upload/t_1080p/{game_info['cover']['image_id']}.jpg"
                
            if 'screenshots' in game_info and len(game_info['screenshots']) > 0:
                bg_id = game_info['screenshots'][0]['image_id']
                game_info['bg_url'] = f"https://images.igdb.com/igdb/image/upload/t_1080p/{bg_id}.jpg"
            else:
                game_info['bg_url'] = None

    return render_template('game_detail.html', game=game_info)

@app.route('/mylist')
def mylist():
    user_list = [
        {"name": "GTA Online", "status": "Playing", "user_score": 8},
        {"name": "Detroit: Become Human", "status": "Completed", "user_score": 9}
    ]
    return render_template('mylist.html', user_games=user_list)

@app.route('/profile', methods=['GET', 'POST'])
def profile():
    global current_user
    
    if request.method == 'POST':
        # 1. Update text fields
        if 'username' in request.form:
            current_user['username'] = request.form.get('username')
        if 'bio' in request.form:
            current_user['bio'] = request.form.get('bio')
            
        # 2. Handle File Upload
        if 'profile_picture' in request.files:
            file = request.files['profile_picture']
            if file and file.filename != '':
                filename = secure_filename(file.filename)
                file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                file.save(file_path)
                current_user['avatar'] = url_for('static', filename=f'uploads/{filename}')
                
        return redirect(url_for('profile'))

    return render_template('profile.html', user=current_user)

if __name__ == '__main__':
    app.run(debug=True, port=5000)