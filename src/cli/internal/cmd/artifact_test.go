package cmd

import (
	"bytes"
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
	"testing"
	"time"
)

func TestArtifactListSupportsPageSizeAndPageToken(t *testing.T) {
	var (
		mu             sync.Mutex
		requestedPath  string
		requestedQuery string
	)
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		requestedPath = r.URL.Path
		requestedQuery = r.URL.RawQuery
		mu.Unlock()
		w.Header().Set("Content-Type", "application/json")
		_, _ = w.Write([]byte(`{"artifacts":[],"nextPageToken":"tok-2","totalCount":0}`))
	}))
	defer server.Close()

	opts := &rootOptions{server: server.URL + "/loom/v1", timeout: time.Second, output: "json"}
	cmd := newArtifactListCmd(opts)
	cmd.SetOut(&bytes.Buffer{})
	cmd.SetArgs([]string{"run-1", "--page-size", "5", "--page-token", "tok-1"})

	if err := cmd.Execute(); err != nil {
		t.Fatalf("artifact list command error = %v", err)
	}
	mu.Lock()
	gotPath, gotQuery := requestedPath, requestedQuery
	mu.Unlock()
	if gotPath != "/loom/v1/users/me/runs/run-1/artifacts" {
		t.Fatalf("path=%q want artifacts endpoint", gotPath)
	}
	if gotQuery != "pageSize=5&pageToken=tok-1" {
		t.Fatalf("query=%q want pageSize=5&pageToken=tok-1", gotQuery)
	}
}

func TestArtifactListRejectsUnsupportedFilterFlags(t *testing.T) {
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		t.Fatal("server should not be called for unsupported flags")
	}))
	defer server.Close()

	opts := &rootOptions{server: server.URL + "/loom/v1", timeout: time.Second}
	for _, flag := range []string{"--task-id", "--step-id"} {
		cmd := newArtifactListCmd(opts)
		cmd.SetArgs([]string{"run-1", flag, "value"})

		err := cmd.Execute()
		if err == nil || !strings.Contains(err.Error(), "unknown flag: "+flag) {
			t.Fatalf("flag %s error=%v want unknown flag", flag, err)
		}
	}
}

func TestArtifactDownloadRejectsUnsupportedFilterFlags(t *testing.T) {
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		t.Fatal("server should not be called for unsupported flags")
	}))
	defer server.Close()

	opts := &rootOptions{server: server.URL + "/loom/v1", timeout: time.Second}
	for _, flag := range []string{"--task-id", "--step-id"} {
		cmd := newArtifactDownloadCmd(opts)
		cmd.SetArgs([]string{"run-1", flag, "value"})

		err := cmd.Execute()
		if err == nil || !strings.Contains(err.Error(), "unknown flag: "+flag) {
			t.Fatalf("flag %s error=%v want unknown flag", flag, err)
		}
	}
}

func TestArtifactDownloadMultiPageAndCrossPageCollisionFreeFilenames(t *testing.T) {
	const totalArtifacts = 250
	var (
		mu               sync.Mutex
		requestedQueries []string
		baseURL          string
	)
	server := httptest.NewUnstartedServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if strings.HasPrefix(r.URL.Path, "/blob/") {
			_, _ = w.Write([]byte("content-" + strings.TrimPrefix(r.URL.Path, "/blob/")))
			return
		}
		if r.URL.Path != "/loom/v1/users/me/runs/run-1/artifacts" {
			http.NotFound(w, r)
			return
		}
		mu.Lock()
		requestedQueries = append(requestedQueries, r.URL.RawQuery)
		mu.Unlock()
		offset := 0
		if tok := r.URL.Query().Get("pageToken"); tok != "" {
			var err error
			offset, err = strconv.Atoi(tok)
			if err != nil {
				http.Error(w, "bad token", http.StatusBadRequest)
				return
			}
		}
		end := min(totalArtifacts, offset+200)
		pageItems := make([]map[string]any, 0, end-offset)
		for i := offset; i < end; i++ {
			id := fmt.Sprintf("artifact-%03d", i+1)
			// Every item across page 1 and page 2 shares remote basename 0000.mp4 to verify cross-page deduplication.
			pageItems = append(pageItems, map[string]any{
				"artifactId": id,
				"mimeType":   "video/mp4",
				"accessUrl":  fmt.Sprintf("%s/blob/%s/0000.mp4", baseURL, id),
			})
		}
		next := ""
		if end < totalArtifacts {
			next = strconv.Itoa(end)
		}
		w.Header().Set("Content-Type", "application/json")
		_ = json.NewEncoder(w).Encode(map[string]any{
			"artifacts":     pageItems,
			"nextPageToken": next,
			"totalCount":    totalArtifacts,
		})
	}))
	baseURL = "http://" + server.Listener.Addr().String()
	server.Start()
	defer server.Close()

	outputDir := filepath.Join(t.TempDir(), "artifacts")
	opts := &rootOptions{server: server.URL + "/loom/v1", timeout: 3 * time.Second, output: "json"}
	cmd := newArtifactDownloadCmd(opts)
	var out bytes.Buffer
	cmd.SetOut(&out)
	cmd.SetArgs([]string{"run-1", "--output-dir", outputDir})

	if err := cmd.Execute(); err != nil {
		t.Fatalf("artifact download command error = %v", err)
	}
	mu.Lock()
	gotQueries := append([]string(nil), requestedQueries...)
	mu.Unlock()
	if len(gotQueries) != 2 || gotQueries[0] != "pageSize=200" || gotQueries[1] != "pageSize=200&pageToken=200" {
		t.Fatalf("queries=%v want 2 pages", gotQueries)
	}
	entries, err := os.ReadDir(outputDir)
	if err != nil {
		t.Fatalf("ReadDir: %v", err)
	}
	if len(entries) != totalArtifacts {
		t.Fatalf("downloaded files=%d want %d", len(entries), totalArtifacts)
	}
	for _, i := range []int{1, 200, 201, 250} {
		id := fmt.Sprintf("artifact-%03d", i)
		filename := fmt.Sprintf("0000-%s.mp4", id)
		data, err := os.ReadFile(filepath.Join(outputDir, filename))
		if err != nil {
			t.Fatalf("read %s: %v", filename, err)
		}
		want := fmt.Sprintf("content-%s/0000.mp4", id)
		if string(data) != want {
			t.Fatalf("%s=%q want %q", filename, string(data), want)
		}
	}
}

func TestArtifactDownloadPreservesArtifactsWithDuplicateRemoteFilenames(t *testing.T) {
	var baseURL string
	server := httptest.NewUnstartedServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		switch r.URL.Path {
		case "/loom/v1/users/me/runs/run-1/artifacts":
			w.Header().Set("Content-Type", "application/json")
			_, _ = fmt.Fprintf(w, `{
				"artifacts": [
					{"artifactId":"artifact-1","mimeType":"video/mp4","accessUrl":%q},
					{"artifactId":"artifact-2","mimeType":"video/mp4","accessUrl":%q}
				]
			}`, baseURL+"/task-1/0000.mp4", baseURL+"/task-2/0000.mp4")
		case "/task-1/0000.mp4":
			_, _ = w.Write([]byte("first"))
		case "/task-2/0000.mp4":
			_, _ = w.Write([]byte("second"))
		default:
			http.NotFound(w, r)
		}
	}))
	baseURL = "http://" + server.Listener.Addr().String()
	server.Start()
	defer server.Close()

	outputDir := t.TempDir()
	opts := &rootOptions{server: server.URL + "/loom/v1", timeout: time.Second, output: "json"}
	cmd := newArtifactDownloadCmd(opts)
	cmd.SetOut(&bytes.Buffer{})
	cmd.SetArgs([]string{"run-1", "--output-dir", outputDir})

	if err := cmd.Execute(); err != nil {
		t.Fatalf("artifact download command error = %v", err)
	}
	for filename, want := range map[string]string{
		"0000-artifact-1.mp4": "first",
		"0000-artifact-2.mp4": "second",
	} {
		data, err := os.ReadFile(filepath.Join(outputDir, filename))
		if err != nil {
			t.Fatalf("read %s: %v", filename, err)
		}
		if string(data) != want {
			t.Fatalf("%s data=%q want %q", filename, data, want)
		}
	}
}

func TestArtifactDownloadFailClosedAndAllowIncomplete(t *testing.T) {
	t.Run("fail-closed-on-inaccessible-artifact", func(t *testing.T) {
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
			w.Header().Set("Content-Type", "application/json")
			_, _ = w.Write([]byte(`{
				"artifacts": [
					{"artifactId":"artifact-ok","mimeType":"text/plain","inlineText":"hello"},
					{"artifactId":"artifact-inaccessible","mimeType":"image/png"}
				],
				"totalCount": 2
			}`))
		}))
		defer server.Close()

		outDir := filepath.Join(t.TempDir(), "fail-closed")
		opts := &rootOptions{server: server.URL + "/loom/v1", timeout: time.Second, output: "json"}
		cmd := newArtifactDownloadCmd(opts)
		cmd.SetOut(&bytes.Buffer{})
		cmd.SetErr(&bytes.Buffer{})
		cmd.SetArgs([]string{"run-1", "--output-dir", outDir})

		err := cmd.Execute()
		if err == nil || !strings.Contains(err.Error(), "artifact-inaccessible") {
			t.Fatalf("error=%v want fail-closed error on artifact-inaccessible", err)
		}

		// With --allow-incomplete, the accessible artifact is saved and skippedCount=1 is reported.
		allowCmd := newArtifactDownloadCmd(opts)
		var stdout, stderr bytes.Buffer
		allowCmd.SetOut(&stdout)
		allowCmd.SetErr(&stderr)
		allowCmd.SetArgs([]string{"run-1", "--output-dir", outDir, "--allow-incomplete"})
		if err := allowCmd.Execute(); err != nil {
			t.Fatalf("allow-incomplete error = %v", err)
		}
		var result map[string]any
		if err := json.Unmarshal(stdout.Bytes(), &result); err != nil {
			t.Fatalf("decode json: %v", err)
		}
		if result["complete"] != false || result["skippedCount"] != float64(1) {
			t.Fatalf("result=%+v want complete=false skippedCount=1", result)
		}
		data, err := os.ReadFile(filepath.Join(outDir, "artifact-ok.txt"))
		if err != nil || string(data) != "hello" {
			t.Fatalf("saved artifact=%q err=%v", string(data), err)
		}
	})

	t.Run("fail-on-token-cycle-and-count-mismatch", func(t *testing.T) {
		var (
			mu    sync.Mutex
			calls int
		)
		cycleServer := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
			mu.Lock()
			calls++
			callNum := calls
			mu.Unlock()
			w.Header().Set("Content-Type", "application/json")
			_, _ = fmt.Fprintf(w, `{
				"artifacts":[{"artifactId":"art-%d","mimeType":"text/plain","inlineText":"ok"}],
				"nextPageToken":"repeat-me",
				"totalCount":5
			}`, callNum)
		}))
		defer cycleServer.Close()

		opts := &rootOptions{server: cycleServer.URL + "/loom/v1", timeout: time.Second, output: "json"}
		cmd := newArtifactDownloadCmd(opts)
		cmd.SetArgs([]string{"run-1", "--output-dir", filepath.Join(t.TempDir(), "cycle")})
		if err := cmd.Execute(); err == nil || !strings.Contains(err.Error(), "pagination cycle detected") {
			t.Fatalf("cycle error=%v want pagination cycle detected", err)
		}

		shortServer := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
			w.Header().Set("Content-Type", "application/json")
			_, _ = w.Write([]byte(`{
				"artifacts":[{"artifactId":"art-1","mimeType":"text/plain","inlineText":"ok"}],
				"totalCount":3
			}`))
		}))
		defer shortServer.Close()

		shortCmd := newArtifactDownloadCmd(&rootOptions{server: shortServer.URL + "/loom/v1", timeout: time.Second, output: "json"})
		shortCmd.SetArgs([]string{"run-1", "--output-dir", filepath.Join(t.TempDir(), "short")})
		if err := shortCmd.Execute(); err == nil || !strings.Contains(err.Error(), "incomplete artifact list") {
			t.Fatalf("short error=%v want incomplete artifact list", err)
		}
	})
}
