from flask import Flask,render_template
import requests
import json
app = Flask(__name__)

@app.route("/")
def home():
    return render_template("index.html")
@app.route("/about")
def about():
    return "this is about page"
@app.route('/user/<name>')
def user(name):
    return render_template("user.html",username=name,age=18,city='beijing')
@app.route("/todolist")
def todolist():
    todolist = ["learn","write_templates","practise loop"]
    return render_template("todolist.html",todolist=None)
if __name__ == "__main__":
    app.run(debug=True)