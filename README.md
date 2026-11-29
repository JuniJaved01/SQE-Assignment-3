# TaskTracker - SQE Assignment 3 (SE3002)

Small Flask web app (register, login with lockout, task CRUD with status workflow, REST API) plus all test artifacts.

## Setup
```
pip install flask pytest
cd app && python app.py          # app runs at http://127.0.0.1:5000
```
## Run the tests
```
python tests/run_testcases.py    # Task 1/3: 26 black-box test cases -> docs/results.json
python -m pytest tests/test_whitebox.py   # Task 2: 8 path tests for validate_password
cd selenium && npm install && node tasktracker.test.js   # Task 4 (needs Chrome + matching chromedriver, app running)
npm i -g newman && newman run postman/TaskTracker.postman_collection.json   # Task 5
jmeter -n -t jmeter/TaskTracker_Load.jmx -Jthreads=5  -l jmeter/r5.jtl  -e -o jmeter/report5    # Task 6
jmeter -n -t jmeter/TaskTracker_Load.jmx -Jthreads=20 -l jmeter/r20.jtl -e -o jmeter/report20
```
## Layout
`app/` application | `tests/` black/white-box | `selenium/` JS WebDriver | `postman/` collection | `jmeter/` plan + results | `docs/` diagrams and report

## Postman API Tests

The Postman collection `postman/TaskTracker.postman_collection.json` tests the TaskTracker REST API with 10 requests (POST, GET, PUT, DELETE). It covers registering and logging in, creating, listing, updating and deleting a task, and four negative cases: duplicate username (409), wrong password (401), invalid status change (409) and reading a deleted task (404). Each request checks the HTTP status code and selected fields of the JSON response (22 assertions in total).

How to run it with newman:

1. Start the app: `cd app && python app.py` (it runs at http://127.0.0.1:5000).
2. In a second terminal, install newman once: `npm install -g newman`
3. Run the collection from the project folder: `newman run postman/TaskTracker.postman_collection.json`

Each run creates a new random username, so the collection can be run again without errors.