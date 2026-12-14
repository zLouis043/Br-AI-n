import json
import os
import random

from flask import (Flask, render_template, request, redirect, url_for,
                   flash, session)
from flask_sqlalchemy import SQLAlchemy
from flask_login import (UserMixin, LoginManager, login_user, logout_user,
                         login_required, current_user)
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash, check_password_hash

# qui definiamo la cartella in cui si trova questo file. Così possiamo costruire percorsi facilmente accessibili anche dopo essere
# caricati su PythonAnywhere
BASE_DIR = os.path.abspath(os.path.dirname(__file__))

app = Flask(__name__)
# la chiave segreta di default qui in questo caso è solo di ripiego, non dovrebbe essere realmente così
app.config["SECRET_KEY"] = os.environ.get(
    "SECRET_KEY", "nondevileggerequestachiavealtrimentirubiidati")
# impostiamo il file che useremo per il nostro database, basato su sqlite.
app.config["SQLALCHEMY_DATABASE_URI"] = (
    "sqlite:///" + os.path.join(BASE_DIR, "site.db"))

db = SQLAlchemy(app)

# usiamo direttamente loginManager fornitoci per gestire la sessione di login 
login_manager = LoginManager(app)
# se un utente non loggato prova ad aprire una pagina visibile solo post-login allora viene rimandato qui

login_manager.login_view = "login"
login_manager.login_message = "Devi accedere per usare questa pagina."

# ora definiamo dunque il modello con la quale gestiamo l'utente come entità all'interno del database.
# ogni attributo definito qui tramite db.Column diventerà dunque una colonna della tabella user.
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    # definendolo come unique evitiamo che esistano più utenti con lo stesso nick
    nickname = db.Column(db.String(30), unique=True, nullable=False)
    # salviamo l'hash della password, ma la password stessa, in modo tale da evitare breach di sicurezza
    password_hash = db.Column(db.String(256), nullable=False)
    # e infine definiamo la colonna che tiene memorizzato il punteggio al quiz per user
    score = db.Column(db.Integer, default=0, nullable=False)

    def set_password(self, password):
        # come detto qui generiamo l'hash della password e lo savlaimo nell'utente.
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        # e qui invece controlliamo non la password in sé se è corretta ma sempre tramite l'hash
        return check_password_hash(self.password_hash, password)


@login_manager.user_loader
def load_user(user_id):
    # tramite flask-login recuperiamo solo l'id, quindi tramite esso, riusciamo a recuperare 
    # l'oggetto User stesso, recuperando prima lo user effettivo dal database e poi usando il get
    # per convertirlo in un oggetto User
    return db.session.get(User, int(user_id))

# creiamo le tabelle ancora non esistenti ( non tocchiamo tutto ciò che era già presente )
with app.app_context():
    db.create_all()

# tramite un file json in cui sono definite tutte le domande con le annesse risposte riusciamo a caricarle ora
# nella nostra app e quindi possiamo ora usarle.
with open(os.path.join(BASE_DIR, "domande.json"), encoding="utf-8") as f:
    DOMANDE = json.load(f)


@app.route("/")
def home():
    return render_template("home.html")

# validiamo i valori ricevuti tramite la registrazione in maniera tale da non creare 
# un utente non valido per le nostre specifiche
def valida_registrazione(nickname, password, confirm):
    """Restituisce un messaggio di errore, oppure None se i dati sono validi."""
    if not nickname or not password or not confirm:
        return "Compila tutti i campi."
    if not 3 <= len(nickname) <= 30:
        return "Il nickname deve avere tra 3 e 30 caratteri."
    if len(password) < 6:
        return "La password deve avere almeno 6 caratteri."
    if password != confirm:
        return "La conferma della password non corrisponde."
    if User.query.filter_by(nickname=nickname).first():
        return "Esiste già un utente con quel nickname."
    return None


@app.route("/register", methods=["GET", "POST"])
def register():
    # se l'utente è già autenticato è inutile rifargli fare la registrazione. Dovrebbe prima effettuare un logout
    if current_user.is_authenticated:
        return redirect(url_for("home"))

    # l'utente qui ha inviato il form di registrazione
    if request.method == "POST":
        # puliamo il nickname da eventuali spazi in giro in più.
        nickname = request.form.get("nickname", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")

        errore = valida_registrazione(nickname, password, confirm)
        if errore:
            flash(errore, "error")
            # mandiamo solo il nickname indietro per comodità, la password per sicurezza evitiamo
            return render_template("register.html", nickname=nickname)

        user = User(nickname=nickname)
        user.set_password(password)
        db.session.add(user)
        try:
            db.session.commit()
        except IntegrityError:
            # Blocchiamo il caso in cui due persone possano registrarsi contemporaneamente con lo stesso nick.
            # In quel caso il primo utente che è riuscito a registrarsi verrà registrato, il secondo dato che 
            # il nome utente deve essere unico verrà bloccato.
            db.session.rollback()
            flash("Esiste già un utente con quel nickname.", "error")
            return render_template("register.html", nickname=nickname)

        flash("Registrazione completata! Ora puoi accedere.", "success")
        # rimandiamo ora l'utente al login per confermare la registrazione effettuata
        return redirect(url_for("login"))

    # l'utente non ha ancora inviato il form, ha solo aperto la pagina
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("home"))

    if request.method == "POST":
        nickname = request.form.get("nickname", "").strip()
        password = request.form.get("password", "")

        user = User.query.filter_by(nickname=nickname).first()
        # se l'utente esiste e la password è corretta effettui effettivamente il login
        if user and user.check_password(password):
            login_user(user)
            flash(f"Benvenuto, {user.nickname}!", "success")
            return redirect(url_for("home"))

        # suggeriamo all'utente che può aver inserito nickname o password errati e come per la registrazione 
        # rinviamo indietro il nickname ma non la password sempre per lo stesso motio di sicurezza
        flash("Nickname o password errati.", "error")
        return render_template("login.html", nickname=nickname)

    return render_template("login.html")


@app.route("/logout")
@login_required # solo per chi è effettivamente loggato
def logout():
    logout_user()
    flash("Sei uscito dall'account.", "success")
    return redirect(url_for("home"))


def nuova_domanda():
    """Sceglie una domanda a caso (evitando le ultime 5) e mescola le risposte.

    In sessione salviamo SOLO l'indice della domanda e l'ordine mescolato:
    la risposta corretta resta sul server, nel file JSON.
    """
    recenti = session.get("recenti", []) # recuperiamo le ultime domande fatte per evitare ripetizioni
    candidate = [i for i in range(len(DOMANDE)) if i not in recenti] # da qui recuperiamo la lista di indici dalle domande non ancora fatte
    if not candidate:
        recenti = []
        candidate = list(range(len(DOMANDE)))
    qid = random.choice(candidate) # effettuiamo una scelta casuale
    ordine = [0, 1, 2, 3]
    random.shuffle(ordine) # mescoliamo l'ordine delle risposte in maniera tale da rendere il tutto ancora meno monotono

    session["qid"] = qid
    session["ordine"] = ordine
    session["recenti"] = (recenti + [qid])[-5:] # quindi salvo in memoria le ultime 5 domande uscite recentemente 


@app.route("/quiz", methods=["GET", "POST"])
@login_required
def quiz():
    # l'utente ha cliccato su una rispsota
    if request.method == "POST":
        # il pop legge il valore e lo toglie dalla sessione, una domanda si può rispondere
        # solo una volta sola, ricaricando la pagina dunque non si ripete
        qid = session.pop("qid", None)
        ordine = session.pop("ordine", None)
        # il form manda la posizione del bottone cliccato
        scelta = request.form.get("risposta", type=int)

        # controllo della validità dei dati
        if qid is not None and ordine is not None and scelta in range(4):
            domanda = DOMANDE[qid]
            # qui tramite ordine[scelta] ritraduciamo indietro la posizione cliccata 
            # all'indice originale della risposta , in modo da confrontare effettivamente quella corretta
            if ordine[scelta] == domanda["corretta"]:
                current_user.score += 1
                db.session.commit()
                flash("Risposta esatta! +1 punto", "success")
            else:
                giusta = domanda["risposte"][domanda["corretta"]]
                flash(f"Risposta sbagliata. Quella corretta era: {giusta}",
                      "error")
        # infine rimandiamo di nuovo alla pagina di quiz in GET però così da ottenere una nuova domanda
        return redirect(url_for("quiz"))

    # e qui dunque in GET, se non c'è una domanda in corso ne estraggo una nuova, se c'è
    # la mantengo, quindi ricaricare la pagina non cambia la domanda 
    if "qid" not in session or "ordine" not in session:
        nuova_domanda()

    domanda = DOMANDE[session["qid"]]
    # costruiamo dunque la lista delle risposte nell'ordine mescolato
    risposte = [domanda["risposte"][i] for i in session["ordine"]]

    return render_template("quiz.html", domanda=domanda["domanda"],
                       risposte=risposte)

@app.route("/classifica")
@login_required
def classifica():
    utenti = User.query.order_by(User.score.desc(), User.nickname).all()
    return render_template("classifica.html", classifica=utenti)

if __name__ == "__main__":
    app.run(debug=True)
