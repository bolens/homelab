package handlers

import (
    "encoding/json"
    "net/http"
    "net/http/httptest"
    "net/url"
    "strings"
    "testing"
    "ladder/pkg/ruleset"
)

func TestRenderedPage(t *testing.T) {
    originalHost, originalRules, originalAllowed := flareSolverrHost, rulesSet, allowedDomains
    defer func(){ flareSolverrHost, rulesSet, allowedDomains = originalHost, originalRules, originalAllowed }()
    targetCalls, solverCalls := 0, 0
    target := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter,r *http.Request){targetCalls++;w.Header().Set("Content-Type","text/css");w.Write([]byte("body{color:blue}"))}))
    defer target.Close()
    targetURL,_ := url.Parse(target.URL)
    solver := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter,r *http.Request){
        solverCalls++
        var request FlareSolverrRequest
        if err:=json.NewDecoder(r.Body).Decode(&request);err!=nil || request.Cmd!="request.get" {t.Error("invalid solver request")}
        w.Header().Set("Content-Type","application/json")
        w.Write([]byte(`{"status":"ok","solution":{"status":200,"response":"<html><body>rendered-fixture</body></html>"}}`))
    }))
    defer solver.Close()
    flareSolverrHost=solver.URL
    allowedDomains=nil
    rulesSet=ruleset.RuleSet{{Domain:targetURL.Host,UseFlareSolverr:true}}
    body,_,response,err:=fetchSite(target.URL+"/article",nil)
    if err!=nil || !strings.Contains(body,"rendered-fixture") || response.StatusCode!=200 || targetCalls!=0 || solverCalls!=1 {t.Fatalf("rendered response not used: err=%v target=%d solver=%d",err,targetCalls,solverCalls)}
    body,_,_,err=fetchSite(target.URL+"/style.css",nil)
    if err!=nil || !strings.Contains(body,"color:blue") || targetCalls!=1 || solverCalls!=1 {t.Fatal("static asset entered solver")}
    flareSolverrHost=target.URL
    if _,_,err=getFlareSolverrPage(target.URL);err==nil {t.Fatal("invalid solver response accepted")}
    flareSolverrHost=""
    if _,_,err=getFlareSolverrPage(target.URL);err==nil {t.Fatal("missing solver accepted")}
}
