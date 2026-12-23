# Helpers for docs/first-sign-in-test-plan.md. Use after `. .qa/env.sh`:
#   . docs/qa_fixtures/first_sign_in.sh
# A browser is a cookie file, .qa/<name>.jar, so that a restart does not touch it.
SOMETHING_WRONG='{"detail":"Something went wrong. Please try again, or check the container log."}'
APP_LOG="$QA/app-output.log"
MANAGER_LOG="$QA/data/log/manager.log"

# fresh                     the seeded data, without a stored password
fresh() { python3 docs/qa_server.py reset "" >/dev/null && rm "$QA/data/auth.json"; }
# restart [NAME=VALUE ...]  a new process of the app. Its own sign-in may fail: the login changes here
restart() { env "$@" python3 docs/qa_server.py restart >/dev/null; }
# signin BROWSER NAME PASSWORD      sign in; prints the page it leads to
signin() { rm -f "$QA/$1.jar"; curl -s -o /dev/null -w '%{redirect_url}' -c "$QA/$1.jar" --data-urlencode "username=$2" --data-urlencode "password=$3" "$U/login" | sed "s|^$U||"; }
# as BROWSER ARGS...        curl with the session of that browser
as() { _b=$1; shift; curl -s -b "$QA/$_b.jar" "$@"; }
# to BROWSER PATH [ARGS...] status, and the page it leads to if there is one
to() { _b=$1; _p=$2; shift 2; as "$_b" -o /dev/null -w '%{http_code} %{redirect_url}' "$@" "$U$_p" | sed -e "s|$U||" -e 's/ $//'; }
# json BROWSER PATH JSON    POST; prints the answer and the status
json() { as "$1" -w ' %{http_code}' -H 'Content-Type: application/json' -d "$3" "$U$2"; }
# first BROWSER PASSWORD [CONFIRM]           the forced change
first() { json "$1" /api/auth/first-password "{\"new_password\":\"$2\",\"confirm_password\":\"${3-$2}\"}"; }
# change BROWSER CURRENT PASSWORD [CONFIRM]  the change in the Account tab
change() { json "$1" /api/auth/password "{\"current_password\":\"$2\",\"new_password\":\"$3\",\"confirm_password\":\"${4-$3}\"}"; }
# state                     fingerprint of every data file and of the requests to Docker
state() { (cd "$QA" && find data docker.log -type f 2>/dev/null | sort | tr '\n' '\0' | xargs -0 shasum) | shasum | cut -c1-12; }
