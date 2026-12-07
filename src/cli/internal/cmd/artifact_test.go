package cmd

import (
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"testing"
	"time"
)

func TestArtifactListOnlySendsSupportedQueryParams(t *testing.T) {
	var requestedPath string
	var requestedQuery string
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		requestedPath = r.URL.Path
		requestedQuery = r.URL.RawQuery
		w.Header().Set("Content-Type", "application/json")
		_, _ = w.Write([]byte(`{"artifacts":[]}`))
	}))
	defer server.Close()

	opts := &rootOptions{server: server.URL + "/loom/v1", timeout: time.Second, output: "json"}
	cmd := newArtifactListCmd(opts)
	cmd.SetArgs([]string{"run-1", "--page-size", "5"})

	if err := cmd.Execute(); err != nil {
		t.Fatalf("artifact list command error = %v", err)
	}
	if requestedPath != "/loom/v1/users/me/runs/run-1/artifacts" {
		t.Fatalf("path=%q want artifacts endpoint", requestedPath)
	}
	if requestedQuery != "pageSize=5" {
		t.Fatalf("query=%q want pageSize=5", requestedQuery)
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

func TestArtifactDownloadPreservesArtifactsWithDuplicateRemoteFilenames(t *testing.T) {
	var server *httptest.Server
	server = httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		switch r.URL.Path {
		case "/loom/v1/users/me/runs/run-1/artifacts":
			w.Header().Set("Content-Type", "application/json")
			_, _ = fmt.Fprintf(w, `{
				"artifacts": [
					{"artifactId":"artifact-1","mimeType":"video/mp4","accessUrl":%q},
					{"artifactId":"artifact-2","mimeType":"video/mp4","accessUrl":%q}
				]
			}`, server.URL+"/task-1/0000.mp4", server.URL+"/task-2/0000.mp4")
		case "/task-1/0000.mp4":
			_, _ = w.Write([]byte("first"))
		case "/task-2/0000.mp4":
			_, _ = w.Write([]byte("second"))
		default:
			http.NotFound(w, r)
		}
	}))
	defer server.Close()

	outputDir := t.TempDir()
	opts := &rootOptions{server: server.URL + "/loom/v1", timeout: time.Second, output: "json"}
	cmd := newArtifactDownloadCmd(opts)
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

func TestArtifactDownloadAllPages(t *testing.T) {
	for _, total := range []int{200, 201, 350} {
		t.Run(strconv.Itoa(total), func(t *testing.T) {
			requests := 0
			server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
				requests++
				start, _ := strconv.Atoi(r.URL.Query().Get("pageToken"))
				if r.URL.Query().Get("pageSize") != "200" {
					t.Error("wrong page size")
				}
				end := min(start+200, total)
				items := make([]artifactEntry, 0, end-start)
				for i := start; i < end; i++ {
					items = append(items, artifactEntry{ArtifactID: fmt.Sprintf("artifact-%d", i), InlineText: fmt.Sprintf("content-%d", i), MimeType: "text/plain"})
				}
				next := ""
				if end < total {
					next = strconv.Itoa(end)
				}
				json.NewEncoder(w).Encode(map[string]any{"items": items, "nextPageToken": next, "totalCount": total})
			}))
			defer server.Close()
			dir := t.TempDir()
			cmd := newArtifactDownloadCmd(&rootOptions{server: server.URL + "/loom/v1", timeout: time.Second, output: "json"})
			cmd.SetOut(io.Discard)
			cmd.SetArgs([]string{"run-1", "-d", dir})
			if err := cmd.Execute(); err != nil {
				t.Fatal(err)
			}
			files, err := os.ReadDir(dir)
			if err != nil {
				t.Fatal(err)
			}
			if len(files) != total || requests != (total+199)/200 {
				t.Fatalf("files=%d requests=%d", len(files), requests)
			}
			for i := 0; i < total; i++ {
				data, err := os.ReadFile(filepath.Join(dir, fmt.Sprintf("artifact-%d.txt", i)))
				if err != nil || string(data) != fmt.Sprintf("content-%d", i) {
					t.Fatalf("artifact %d: %s %v", i, data, err)
				}
			}
		})
	}
}
func TestArtifactDownloadRejectsIncompletePages(t *testing.T) {
	for _, mode := range []string{"error", "cycle", "truncated"} {
		t.Run(mode, func(t *testing.T) {
			server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
				if mode == "error" && r.URL.Query().Get("pageToken") != "" {
					http.Error(w, "failed", 500)
					return
				}
				next := "next"
				if mode == "truncated" {
					next = ""
				}
				json.NewEncoder(w).Encode(map[string]any{"items": []artifactEntry{{ArtifactID: "one", InlineText: "value"}}, "nextPageToken": next, "totalCount": 350})
			}))
			defer server.Close()
			dir := t.TempDir()
			cmd := newArtifactDownloadCmd(&rootOptions{server: server.URL + "/loom/v1", timeout: time.Second, output: "json"})
			cmd.SetOut(io.Discard)
			cmd.SetErr(io.Discard)
			cmd.SetArgs([]string{"run-1", "-d", dir})
			if err := cmd.Execute(); err == nil {
				t.Fatal("incomplete listing must fail")
			}
			files, _ := os.ReadDir(dir)
			if len(files) != 0 {
				t.Fatal("must finish listing before downloading")
			}
		})
	}
}

func TestArtifactDownloadLocalAPI(t *testing.T) {
	server := os.Getenv("LOOMLOOM_DELIVERY_TEST_SERVER")
	if server == "" {
		t.Skip("local Public API integration is opt-in")
	}
	if !strings.HasPrefix(server, "http://127.0.0.1:") {
		t.Fatal("local integration requires loopback")
	}
	dir := os.Getenv("LOOMLOOM_DELIVERY_TEST_OUTPUT")
	if dir == "" {
		t.Fatal("isolated output directory is required")
	}
	cmd := newArtifactDownloadCmd(&rootOptions{server: server, token: "local-fixture", timeout: 5 * time.Second, output: "json"})
	cmd.SetOut(io.Discard)
	cmd.SetArgs([]string{"run", "-d", dir})
	if err := cmd.Execute(); err != nil {
		t.Fatal(err)
	}
}
