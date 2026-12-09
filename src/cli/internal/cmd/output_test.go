package cmd

import (
	"bytes"
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
	"testing"
	"time"
)

func TestOutputListSendsScopeRawJsonAndPageToken(t *testing.T) {
	var (
		mu                sync.Mutex
		gotPath, gotQuery string
	)
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		gotPath = r.URL.Path
		gotQuery = r.URL.RawQuery
		mu.Unlock()
		w.Header().Set("Content-Type", "application/json")
		_, _ = w.Write([]byte(`{
			"items": [
				{
					"outputId": "fallback-id-1",
					"outputKey": "summary",
					"sourceRowIndex": 0,
					"ordinal": 0,
					"kind": "value",
					"mimeType": "application/json",
					"valueJson": "{\"big\":9007199254740993}",
					"sizeBytes": "24"
				},
				{
					"id": "art-1",
					"outputKey": "cover",
					"sourceRowIndex": 0,
					"ordinal": 0,
					"kind": "file",
					"mimeType": "image/png",
					"accessUrl": "https://signed.example/cover.png?sig=secret-token",
					"sizeBytes": 512
				}
			],
			"totalCount": "2",
			"nextPageToken": "cursor-2",
			"collectionComplete": true,
			"runStatus": "completed",
			"failedRowCount": 0
		}`))
	}))
	defer server.Close()

	opts := &rootOptions{server: server.URL + "/loom/v1", timeout: time.Second, output: "json"}
	cmd := newOutputListCmd(opts)
	var out bytes.Buffer
	cmd.SetOut(&out)
	cmd.SetArgs([]string{"run-42", "--scope", "all", "--page-size", "25", "--page-token", "cursor-1"})
	if err := cmd.Execute(); err != nil {
		t.Fatalf("output list json error = %v", err)
	}
	mu.Lock()
	firstPath, firstQuery := gotPath, gotQuery
	mu.Unlock()
	if firstPath != "/loom/v1/users/me/runs/run-42/outputs" {
		t.Fatalf("path=%q want outputs endpoint", firstPath)
	}
	for _, want := range []string{"outputScope=all", "valueEncoding=rawJson", "pageSize=25", "pageToken=cursor-1"} {
		if !strings.Contains(firstQuery, want) {
			t.Fatalf("query=%q missing %q", firstQuery, want)
		}
	}
	var decoded listRunOutputsResponse
	if err := json.Unmarshal(out.Bytes(), &decoded); err != nil {
		t.Fatalf("decode json output: %v", err)
	}
	if len(decoded.Items) != 2 || decoded.Items[0].ID != "fallback-id-1" {
		t.Fatalf("expected outputId fallback to id, got %+v", decoded.Items)
	}
	if decoded.Items[0].ValueJSON != `{"big":9007199254740993}` {
		t.Fatalf("valueJson=%q lost big integer precision", decoded.Items[0].ValueJSON)
	}
	if int(decoded.TotalCount) != 2 || decoded.NextPageToken != "cursor-2" || !decoded.CollectionComplete {
		t.Fatalf("unexpected top-level metadata: %+v", decoded)
	}

	// Text mode must not print raw signed URLs.
	textOpts := &rootOptions{server: server.URL + "/loom/v1", timeout: time.Second, output: "text"}
	textCmd := newOutputListCmd(textOpts)
	var textOut bytes.Buffer
	textCmd.SetOut(&textOut)
	textCmd.SetArgs([]string{"run-42"})
	if err := textCmd.Execute(); err != nil {
		t.Fatalf("output list text error = %v", err)
	}
	mu.Lock()
	secondQuery := gotQuery
	mu.Unlock()
	if !strings.Contains(secondQuery, "outputScope=results") || !strings.Contains(secondQuery, "pageSize=50") {
		t.Fatalf("default query=%q missing outputScope=results or pageSize=50", secondQuery)
	}
	if strings.Contains(textOut.String(), "sig=secret-token") {
		t.Fatalf("text output leaked signed URL: %s", textOut.String())
	}
	if !strings.Contains(textOut.String(), "download_url") || !strings.Contains(textOut.String(), "collection_complete\ttrue") {
		t.Fatalf("unexpected text output: %s", textOut.String())
	}
}

func TestOutputCommandsRejectInvalidScope(t *testing.T) {
	opts := &rootOptions{server: "http://127.0.0.1:9/loom/v1", timeout: time.Second}
	for _, cmd := range []*struct {
		name string
		exec func() error
	}{
		{
			name: "list",
			exec: func() error {
				c := newOutputListCmd(opts)
				c.SetArgs([]string{"run-1", "--scope", "steps"})
				return c.Execute()
			},
		},
		{
			name: "download",
			exec: func() error {
				c := newOutputDownloadCmd(opts)
				c.SetArgs([]string{"run-1", "--scope", "invalid"})
				return c.Execute()
			},
		},
	} {
		if err := cmd.exec(); err == nil || !strings.Contains(err.Error(), "invalid --scope") {
			t.Fatalf("%s error=%v want invalid --scope", cmd.name, err)
		}
	}
}

func TestStaticMIMEDeterministicExtensionTable(t *testing.T) {
	cases := []struct {
		mimeType  string
		accessURL string
		wantExt   string
	}{
		{"text/plain; charset=utf-8", "", ".txt"},
		{"text/markdown", "", ".md"},
		{"text/csv", "", ".csv"},
		{"text/html", "", ".html"},
		{"application/json", "", ".json"},
		{"application/ld+json", "", ".json"},
		{"application/vnd.custom+json; charset=utf-8", "", ".json"},
		{"image/png", "", ".png"},
		{"image/jpeg", "", ".jpg"},
		{"image/webp", "", ".webp"},
		{"image/gif", "", ".gif"},
		{"video/mp4", "", ".mp4"},
		{"video/webm", "", ".webm"},
		{"audio/mpeg", "", ".mp3"},
		{"audio/wav", "", ".wav"},
		{"audio/mp4", "", ".m4a"},
		{"audio/x-m4a", "", ".m4a"},
		{"application/octet-stream", "https://cdn.example/files/archive.zip?sig=1", ".zip"},
		{"application/octet-stream", "https://cdn.example/files/no-ext?sig=1", ".bin"},
		{"application/x-unknown", "https://cdn.example/files/bad.e_x$t", ".bin"},
	}

	for _, tc := range cases {
		got := staticExtensionForDeliverable(deliverableItem{
			Kind:      "file",
			MimeType:  tc.mimeType,
			AccessURL: tc.accessURL,
		})
		if got != tc.wantExt {
			t.Fatalf("mime=%q url=%q got=%q want=%q", tc.mimeType, tc.accessURL, got, tc.wantExt)
		}
	}
}

type expectedDeliverableFile struct {
	filename string
	content  string
}

func buildMixedDeliverableDataset(baseURL string, count int) ([]map[string]any, map[string][]byte, []expectedDeliverableFile) {
	items := make([]map[string]any, 0, count)
	blobs := make(map[string][]byte)
	expected := make([]expectedDeliverableFile, 0, count)

	// 5 items per row:
	// 0: prompt (text/plain value)
	// 1: meta (application/json value with big integer > 2^53)
	// 2: cover (image/png file)
	// 3: gallery ordinal 0 (image/jpeg file)
	// 4: gallery ordinal 1 (image/jpeg file)
	maxRowIdx := (count - 1) / 5
	rowWidth := max(4, len(strconv.Itoa(maxRowIdx+1)))

	// Count how many gallery items will actually be emitted in the final partial row.
	type slot struct {
		row int
		key string
	}
	slotCounts := make(map[slot]int)
	for i := 0; i < count; i++ {
		rowIdx := i / 5
		switch i % 5 {
		case 0:
			slotCounts[slot{rowIdx, "prompt"}]++
		case 1:
			slotCounts[slot{rowIdx, "meta"}]++
		case 2:
			slotCounts[slot{rowIdx, "cover"}]++
		case 3, 4:
			slotCounts[slot{rowIdx, "gallery"}]++
		}
	}

	for i := 0; i < count; i++ {
		rowIdx := i / 5
		rowPrefix := fmt.Sprintf("row-%0*d", rowWidth, rowIdx+1)
		switch i % 5 {
		case 0:
			id := fmt.Sprintf("val_prompt_%04d", i)
			content := fmt.Sprintf("Prompt for row %d\nLine 2", rowIdx+1)
			// Simulate protojson EmitUnpopulated: true with empty valueJson/accessUrl.
			items = append(items, map[string]any{
				"id":             id,
				"outputId":       id,
				"outputKey":      "prompt",
				"sourceRowIndex": rowIdx,
				"ordinal":        0,
				"kind":           "value",
				"mimeType":       "text/plain; charset=utf-8",
				"inlineText":     content,
				"valueJson":      "",
				"accessUrl":      "",
				"sizeBytes":      strconv.Itoa(len(content)),
			})
			expected = append(expected, expectedDeliverableFile{
				filename: rowPrefix + "_prompt.txt",
				content:  content,
			})
		case 1:
			id := fmt.Sprintf("val_meta_%04d", i)
			bigInt := fmt.Sprintf("900719925474%04d", i+1001)
			rawJSON := fmt.Sprintf(`{"row":%d,"traceId":%s,"ratio":0.1234567890123456789}`, rowIdx+1, bigInt)
			items = append(items, map[string]any{
				"id":             id,
				"outputId":       id,
				"outputKey":      "meta",
				"sourceRowIndex": rowIdx,
				"ordinal":        0,
				"kind":           "value",
				"mimeType":       "application/json",
				"inlineText":     "",
				"valueJson":      rawJSON,
				"accessUrl":      "",
				"sizeBytes":      len(rawJSON),
			})
			expected = append(expected, expectedDeliverableFile{
				filename: rowPrefix + "_meta.json",
				content:  rawJSON,
			})
		case 2:
			id := fmt.Sprintf("art_cover_%04d", i)
			blobPath := fmt.Sprintf("/storage/%s/0000.png", id)
			content := fmt.Sprintf("PNG_BYTES_ROW_%d_ITEM_%d", rowIdx+1, i)
			blobs[blobPath] = []byte(content)
			items = append(items, map[string]any{
				"id":             id,
				"outputId":       id,
				"outputKey":      "cover",
				"sourceRowIndex": rowIdx,
				"ordinal":        0,
				"kind":           "file",
				"mimeType":       "image/png",
				"inlineText":     "",
				"valueJson":      "",
				"accessUrl":      baseURL + blobPath,
				"sizeBytes":      len(content),
			})
			expected = append(expected, expectedDeliverableFile{
				filename: rowPrefix + "_cover.png",
				content:  content,
			})
		case 3, 4:
			ordinal := (i % 5) - 3
			id := fmt.Sprintf("art_gallery_%04d", i)
			// Intentionally give every remote URL the identical basename 0000.jpg to prove no collision.
			blobPath := fmt.Sprintf("/storage/row-%d-ord-%d/0000.jpg", rowIdx, ordinal)
			content := fmt.Sprintf("JPEG_GALLERY_ROW_%d_ORD_%d", rowIdx+1, ordinal)
			blobs[blobPath] = []byte(content)
			items = append(items, map[string]any{
				"id":             id,
				"outputId":       id,
				"outputKey":      "gallery",
				"sourceRowIndex": rowIdx,
				"ordinal":        ordinal,
				"kind":           "file",
				"mimeType":       "image/jpeg",
				"inlineText":     "",
				"valueJson":      "",
				"accessUrl":      baseURL + blobPath,
				"sizeBytes":      len(content),
			})
			filename := fmt.Sprintf("%s_gallery_%02d.jpg", rowPrefix, ordinal+1)
			if slotCounts[slot{rowIdx, "gallery"}] == 1 && ordinal == 0 {
				filename = rowPrefix + "_gallery.jpg"
			}
			expected = append(expected, expectedDeliverableFile{
				filename: filename,
				content:  content,
			})
		}
	}
	return items, blobs, expected
}

func TestOutputDownloadMixedMultiPageCounts(t *testing.T) {
	for _, totalItems := range []int{200, 201, 350} {
		t.Run(fmt.Sprintf("items=%d", totalItems), func(t *testing.T) {
			var (
				mu          sync.Mutex
				items       []map[string]any
				blobs       map[string][]byte
				expected    []expectedDeliverableFile
				pageQueries []string
			)

			server := httptest.NewUnstartedServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
				if data, ok := blobs[r.URL.Path]; ok {
					w.WriteHeader(http.StatusOK)
					_, _ = w.Write(data)
					return
				}
				if r.URL.Path != "/loom/v1/users/me/runs/run-multi/outputs" {
					http.NotFound(w, r)
					return
				}
				mu.Lock()
				pageQueries = append(pageQueries, r.URL.RawQuery)
				mu.Unlock()
				q := r.URL.Query()
				if q.Get("outputScope") != "results" || q.Get("valueEncoding") != "rawJson" || q.Get("pageSize") != "200" {
					t.Errorf("unexpected query params: %s", r.URL.RawQuery)
				}
				offset := 0
				if tok := q.Get("pageToken"); tok != "" {
					if !strings.HasPrefix(tok, "ks_") {
						http.Error(w, `{"error":"bad pageToken"}`, http.StatusBadRequest)
						return
					}
					parsed, err := strconv.Atoi(strings.TrimPrefix(tok, "ks_"))
					if err != nil {
						http.Error(w, `{"error":"bad pageToken"}`, http.StatusBadRequest)
						return
					}
					offset = parsed
				}
				end := min(len(items), offset+200)
				nextToken := ""
				if end < len(items) {
					nextToken = fmt.Sprintf("ks_%d", end)
				}
				w.Header().Set("Content-Type", "application/json")
				_ = json.NewEncoder(w).Encode(map[string]any{
					"items":              items[offset:end],
					"totalCount":         strconv.Itoa(len(items)),
					"nextPageToken":      nextToken,
					"collectionComplete": true,
					"runStatus":          "completed",
					"failedRowCount":     0,
				})
			}))
			baseURL := "http://" + server.Listener.Addr().String()
			items, blobs, expected = buildMixedDeliverableDataset(baseURL, totalItems)
			server.Start()
			defer server.Close()

			outDir := filepath.Join(t.TempDir(), "deliverables")
			opts := &rootOptions{server: server.URL + "/loom/v1", timeout: 5 * time.Second, output: "json"}
			cmd := newOutputDownloadCmd(opts)
			var stdout, stderr bytes.Buffer
			cmd.SetOut(&stdout)
			cmd.SetErr(&stderr)
			cmd.SetArgs([]string{"run-multi", "--output-dir", outDir})

			if err := cmd.Execute(); err != nil {
				t.Fatalf("output download (%d) error = %v", totalItems, err)
			}
			if stderr.Len() != 0 {
				t.Fatalf("unexpected stderr warnings on complete run: %s", stderr.String())
			}

			wantPages := (totalItems + 199) / 200
			mu.Lock()
			gotQueries := append([]string(nil), pageQueries...)
			mu.Unlock()
			if len(gotQueries) != wantPages {
				t.Fatalf("pages=%d want %d (queries=%v)", len(gotQueries), wantPages, gotQueries)
			}

			var result struct {
				Complete           bool `json:"complete"`
				CollectionComplete bool `json:"collectionComplete"`
				FailedRowCount     int  `json:"failedRowCount"`
				TotalCount         int  `json:"totalCount"`
				DownloadedCount    int  `json:"downloadedCount"`
				SkippedCount       int  `json:"skippedCount"`
				Downloads          []struct {
					Filename string `json:"filename"`
					Bytes    int    `json:"bytes"`
				} `json:"downloads"`
			}
			if err := json.Unmarshal(stdout.Bytes(), &result); err != nil {
				t.Fatalf("decode download json: %v\n%s", err, stdout.String())
			}
			if !result.Complete || !result.CollectionComplete || result.FailedRowCount != 0 || result.SkippedCount != 0 {
				t.Fatalf("unexpected completion state: %+v", result)
			}
			if result.TotalCount != totalItems || result.DownloadedCount != totalItems || len(result.Downloads) != totalItems {
				t.Fatalf("counts mismatch: got %+v want %d", result, totalItems)
			}

			entries, err := os.ReadDir(outDir)
			if err != nil {
				t.Fatalf("ReadDir: %v", err)
			}
			if len(entries) != totalItems {
				t.Fatalf("files on disk=%d want %d", len(entries), totalItems)
			}

			for _, exp := range expected {
				gotBytes, err := os.ReadFile(filepath.Join(outDir, exp.filename))
				if err != nil {
					t.Fatalf("missing expected file %s: %v", exp.filename, err)
				}
				if string(gotBytes) != exp.content {
					t.Fatalf("file %s content=%q want %q", exp.filename, string(gotBytes), exp.content)
				}
			}
		})
	}
}

func TestOutputDownloadDynamicRowPaddingOver9999AndScopeAllFallback(t *testing.T) {
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		scope := r.URL.Query().Get("outputScope")
		if scope == "all" {
			_, _ = w.Write([]byte(`{
				"items": [
					{"id":"art_debug_1","outputKey":"","sourceRowIndex":0,"ordinal":0,"kind":"file","mimeType":"text/markdown","inlineText":"# Step 1"},
					{"id":"val_final_1","outputKey":"report","sourceRowIndex":10004,"ordinal":0,"kind":"value","mimeType":"text/plain","inlineText":"row 10005"},
					{"id":"art_nonzero_ord","outputKey":"slides","sourceRowIndex":0,"ordinal":2,"kind":"file","mimeType":"text/html","inlineText":"<p>slide 3</p>"}
				],
				"totalCount": 3,
				"collectionComplete": true,
				"runStatus": "completed",
				"failedRowCount": 0
			}`))
			return
		}
		http.Error(w, "unexpected scope", http.StatusBadRequest)
	}))
	defer server.Close()

	outDir := filepath.Join(t.TempDir(), "out-all")
	opts := &rootOptions{server: server.URL + "/loom/v1", timeout: time.Second, output: "json"}
	cmd := newOutputDownloadCmd(opts)
	cmd.SetOut(&bytes.Buffer{})
	cmd.SetArgs([]string{"run-large-row", "--scope", "all", "--output-dir", outDir})
	if err := cmd.Execute(); err != nil {
		t.Fatalf("output download error = %v", err)
	}

	wantFiles := map[string]string{
		"row-00001_item-art_debug_1.md": "# Step 1",
		"row-10005_report.txt":          "row 10005",
		"row-00001_slides_03.html":      "<p>slide 3</p>",
	}
	for name, want := range wantFiles {
		data, err := os.ReadFile(filepath.Join(outDir, name))
		if err != nil {
			t.Fatalf("read %s: %v", name, err)
		}
		if string(data) != want {
			t.Fatalf("%s=%q want %q", name, string(data), want)
		}
	}
}

func TestOutputDownloadFailClosedGates(t *testing.T) {
	tests := []struct {
		name        string
		handler     func(baseURL string) http.HandlerFunc
		wantErrPart []string
	}{
		{
			name: "collectionComplete=false",
			handler: func(_ string) http.HandlerFunc {
				return func(w http.ResponseWriter, _ *http.Request) {
					w.Header().Set("Content-Type", "application/json")
					_, _ = w.Write([]byte(`{
						"items":[{"id":"v1","outputKey":"prompt","sourceRowIndex":0,"ordinal":0,"kind":"value","mimeType":"text/plain","inlineText":"ok"}],
						"totalCount":1,
						"collectionComplete":false,
						"runStatus":"running",
						"failedRowCount":0,
						"reasons":["OUTPUT_COLLECTION_INCOMPLETE"]
					}`))
				}
			},
			wantErrPart: []string{"collectionComplete=false", "runStatus=running", "OUTPUT_COLLECTION_INCOMPLETE"},
		},
		{
			name: "failedRowCount>0",
			handler: func(_ string) http.HandlerFunc {
				return func(w http.ResponseWriter, _ *http.Request) {
					w.Header().Set("Content-Type", "application/json")
					_, _ = w.Write([]byte(`{
						"items":[{"id":"v1","outputKey":"prompt","sourceRowIndex":0,"ordinal":0,"kind":"value","mimeType":"text/plain","inlineText":"ok"}],
						"totalCount":1,
						"collectionComplete":true,
						"runStatus":"partially_failed",
						"failedRowCount":2
					}`))
				}
			},
			wantErrPart: []string{"failedRowCount=2", "runStatus=partially_failed"},
		},
		{
			name: "received<totalCount",
			handler: func(_ string) http.HandlerFunc {
				return func(w http.ResponseWriter, _ *http.Request) {
					w.Header().Set("Content-Type", "application/json")
					_, _ = w.Write([]byte(`{
						"items":[{"id":"v1","outputKey":"prompt","sourceRowIndex":0,"ordinal":0,"kind":"value","mimeType":"text/plain","inlineText":"ok"}],
						"totalCount":3,
						"collectionComplete":true,
						"runStatus":"completed",
						"failedRowCount":0
					}`))
				}
			},
			wantErrPart: []string{"received=1", "totalCount=3"},
		},
		{
			name: "mid-page-500",
			handler: func(_ string) http.HandlerFunc {
				return func(w http.ResponseWriter, r *http.Request) {
					if r.URL.Query().Get("pageToken") == "page-2" {
						http.Error(w, `{"error":"storage backend timeout"}`, http.StatusInternalServerError)
						return
					}
					w.Header().Set("Content-Type", "application/json")
					_, _ = w.Write([]byte(`{
						"items":[{"id":"v1","outputKey":"prompt","sourceRowIndex":0,"ordinal":0,"kind":"value","mimeType":"text/plain","inlineText":"ok"}],
						"totalCount":2,
						"nextPageToken":"page-2",
						"collectionComplete":true,
						"runStatus":"completed",
						"failedRowCount":0
					}`))
				}
			},
			wantErrPart: []string{"status=500"},
		},
		{
			name: "token-cycle",
			handler: func(_ string) http.HandlerFunc {
				return func(w http.ResponseWriter, _ *http.Request) {
					w.Header().Set("Content-Type", "application/json")
					_, _ = w.Write([]byte(`{
						"items":[{"id":"v1","outputKey":"prompt","sourceRowIndex":0,"ordinal":0,"kind":"value","mimeType":"text/plain","inlineText":"ok"}],
						"totalCount":2,
						"nextPageToken":"loop-token",
						"collectionComplete":true,
						"runStatus":"completed",
						"failedRowCount":0
					}`))
				}
			},
			wantErrPart: []string{"pagination cycle detected"},
		},
		{
			name: "duplicate-id-across-pages",
			handler: func(_ string) http.HandlerFunc {
				var (
					mu    sync.Mutex
					calls int
				)
				return func(w http.ResponseWriter, _ *http.Request) {
					mu.Lock()
					calls++
					callNum := calls
					mu.Unlock()
					next := ""
					if callNum == 1 {
						next = "page-2"
					}
					w.Header().Set("Content-Type", "application/json")
					_, _ = fmt.Fprintf(w, `{
						"items":[{"id":"dup-id","outputKey":"prompt","sourceRowIndex":0,"ordinal":0,"kind":"value","mimeType":"text/plain","inlineText":"ok"}],
						"totalCount":2,
						"nextPageToken":%q,
						"collectionComplete":true,
						"runStatus":"completed",
						"failedRowCount":0
					}`, next)
				}
			},
			wantErrPart: []string{"duplicate deliverable id"},
		},
		{
			name: "missing-item-id",
			handler: func(_ string) http.HandlerFunc {
				return func(w http.ResponseWriter, _ *http.Request) {
					w.Header().Set("Content-Type", "application/json")
					_, _ = w.Write([]byte(`{
						"items":[{"id":"","outputId":"","outputKey":"prompt","sourceRowIndex":0,"ordinal":0,"kind":"value","mimeType":"text/plain","inlineText":"ok"}],
						"totalCount":1,
						"collectionComplete":true,
						"runStatus":"completed",
						"failedRowCount":0
					}`))
				}
			},
			wantErrPart: []string{"missing id"},
		},
		{
			name: "missing-carrier",
			handler: func(_ string) http.HandlerFunc {
				return func(w http.ResponseWriter, _ *http.Request) {
					w.Header().Set("Content-Type", "application/json")
					_, _ = w.Write([]byte(`{
						"items":[{"id":"art_empty","outputKey":"image","sourceRowIndex":0,"ordinal":0,"kind":"file","mimeType":"image/png"}],
						"totalCount":1,
						"collectionComplete":true,
						"runStatus":"completed",
						"failedRowCount":0
					}`))
				}
			},
			wantErrPart: []string{"art_empty", "neither inline content nor download URL"},
		},
		{
			name: "broken-accessUrl-leaves-no-partial-files",
			handler: func(baseURL string) http.HandlerFunc {
				return func(w http.ResponseWriter, r *http.Request) {
					switch r.URL.Path {
					case "/good.png":
						_, _ = w.Write([]byte("good-png"))
					case "/expired.png":
						http.Error(w, "signature expired", http.StatusForbidden)
					default:
						w.Header().Set("Content-Type", "application/json")
						_, _ = fmt.Fprintf(w, `{
							"items":[
								{"id":"art_ok","outputKey":"img","sourceRowIndex":0,"ordinal":0,"kind":"file","mimeType":"image/png","accessUrl":%q},
								{"id":"art_bad","outputKey":"img","sourceRowIndex":0,"ordinal":1,"kind":"file","mimeType":"image/png","accessUrl":%q}
							],
							"totalCount":2,
							"collectionComplete":true,
							"runStatus":"completed",
							"failedRowCount":0
						}`, baseURL+"/good.png", baseURL+"/expired.png")
					}
				}
			},
			wantErrPart: []string{"art_bad", "status=403"},
		},
	}

	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			var handler http.HandlerFunc
			srv := httptest.NewUnstartedServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
				handler(w, r)
			}))
			handler = tc.handler("http://" + srv.Listener.Addr().String())
			srv.Start()
			defer srv.Close()

			outDir := filepath.Join(t.TempDir(), "should-not-commit")
			opts := &rootOptions{server: srv.URL + "/loom/v1", timeout: 2 * time.Second, output: "json"}
			cmd := newOutputDownloadCmd(opts)
			var stdout, stderr bytes.Buffer
			cmd.SetOut(&stdout)
			cmd.SetErr(&stderr)
			cmd.SetArgs([]string{"run-fail", "--output-dir", outDir})

			err := cmd.Execute()
			if err == nil {
				t.Fatalf("expected non-zero error for %s, got nil (stdout=%s)", tc.name, stdout.String())
			}

			for _, part := range tc.wantErrPart {
				if !strings.Contains(err.Error(), part) {
					t.Fatalf("error=%q missing %q", err.Error(), part)
				}
			}

			if entries, statErr := os.ReadDir(outDir); statErr == nil && len(entries) > 0 {
				t.Fatalf("fail-closed run left %d partial files on disk: %v", len(entries), entries)
			}
		})
	}
}

func TestOutputDownloadAllowIncompleteSavesReadyItemsAndReportsCounts(t *testing.T) {
	var baseURL string
	server := httptest.NewUnstartedServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		switch r.URL.Path {
		case "/ok.png":
			_, _ = w.Write([]byte("PNG_OK"))
		case "/broken.png":
			http.Error(w, "gone", http.StatusNotFound)
		case "/loom/v1/users/me/runs/run-partial/outputs":
			w.Header().Set("Content-Type", "application/json")
			_, _ = fmt.Fprintf(w, `{
				"items":[
					{"id":"val_1","outputKey":"prompt","sourceRowIndex":0,"ordinal":0,"kind":"value","mimeType":"text/plain","inlineText":"row 1 prompt"},
					{"id":"art_1","outputKey":"image","sourceRowIndex":0,"ordinal":0,"kind":"file","mimeType":"image/png","accessUrl":%q},
					{"id":"art_broken_url","outputKey":"image","sourceRowIndex":1,"ordinal":0,"kind":"file","mimeType":"image/png","accessUrl":%q},
					{"id":"art_no_url","outputKey":"image","sourceRowIndex":2,"ordinal":0,"kind":"file","mimeType":"image/png"}
				],
				"totalCount": 5,
				"collectionComplete": false,
				"runStatus": "partially_failed",
				"failedRowCount": 2
			}`, baseURL+"/ok.png", baseURL+"/broken.png")
		default:
			http.NotFound(w, r)
		}
	}))
	baseURL = "http://" + server.Listener.Addr().String()
	server.Start()
	defer server.Close()

	outDir := filepath.Join(t.TempDir(), "partial-out")
	opts := &rootOptions{server: server.URL + "/loom/v1", timeout: 2 * time.Second, output: "json"}
	cmd := newOutputDownloadCmd(opts)
	var stdout, stderr bytes.Buffer
	cmd.SetOut(&stdout)
	cmd.SetErr(&stderr)
	cmd.SetArgs([]string{"run-partial", "--output-dir", outDir, "--allow-incomplete"})

	if err := cmd.Execute(); err != nil {
		t.Fatalf("allow-incomplete returned error = %v", err)
	}
	if !strings.Contains(stderr.String(), "incomplete deliverable download") || !strings.Contains(stderr.String(), "skippedCount=2") {
		t.Fatalf("stderr=%q missing incomplete warning details", stderr.String())
	}

	var result map[string]any
	if err := json.Unmarshal(stdout.Bytes(), &result); err != nil {
		t.Fatalf("decode json: %v", err)
	}
	if result["complete"] != false || result["collectionComplete"] != false {
		t.Fatalf("expected complete=false, got %+v", result)
	}
	if result["failedRowCount"] != float64(2) || result["skippedCount"] != float64(2) || result["downloadedCount"] != float64(2) {
		t.Fatalf("unexpected counts in json output: %+v", result)
	}

	for name, want := range map[string]string{
		"row-0001_prompt.txt": "row 1 prompt",
		"row-0001_image.png":  "PNG_OK",
	} {
		got, err := os.ReadFile(filepath.Join(outDir, name))
		if err != nil {
			t.Fatalf("read %s: %v", name, err)
		}
		if string(got) != want {
			t.Fatalf("%s=%q want %q", name, string(got), want)
		}
	}
}

func buildTestLoomLoomBinary(t *testing.T) string {
	t.Helper()
	cliRoot := filepath.Join(findRepoRoot(t), "src", "cli")
	binPath := filepath.Join(t.TempDir(), "loomloom")
	buildCmd := exec.Command("go", "build", "-buildvcs=false", "-o", binPath, "./cmd/loomloom")
	buildCmd.Dir = cliRoot
	if out, err := buildCmd.CombinedOutput(); err != nil {
		t.Fatalf("build loomloom binary: %v\n%s", err, string(out))
	}
	return binPath
}

func TestOutputDownloadRealBinaryWithLoopbackHook(t *testing.T) {
	binPath := buildTestLoomLoomBinary(t)

	var (
		mu       sync.Mutex
		items    []map[string]any
		blobs    map[string][]byte
		expected []expectedDeliverableFile
		gotAuth  string
	)
	server := httptest.NewUnstartedServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if data, ok := blobs[r.URL.Path]; ok {
			_, _ = w.Write(data)
			return
		}
		if r.URL.Path != "/loom/v1/users/me/runs/run-bin-350/outputs" {
			http.NotFound(w, r)
			return
		}
		mu.Lock()
		gotAuth = r.Header.Get("Authorization")
		mu.Unlock()
		offset := 0
		if tok := r.URL.Query().Get("pageToken"); tok != "" {
			offset, _ = strconv.Atoi(strings.TrimPrefix(tok, "cursor_"))
		}
		end := min(len(items), offset+200)
		next := ""
		if end < len(items) {
			next = fmt.Sprintf("cursor_%d", end)
		}
		w.Header().Set("Content-Type", "application/json")
		_ = json.NewEncoder(w).Encode(map[string]any{
			"items":              items[offset:end],
			"totalCount":         len(items),
			"nextPageToken":      next,
			"collectionComplete": true,
			"runStatus":          "completed",
			"failedRowCount":     0,
		})
	}))
	baseURL := "http://" + server.Listener.Addr().String()
	items, blobs, expected = buildMixedDeliverableDataset(baseURL, 350)
	server.Start()
	defer server.Close()

	cleanHome := t.TempDir()
	outDir := filepath.Join(t.TempDir(), "bin-350")
	cmd := exec.Command(binPath, "--output", "json", "output", "download", "run-bin-350", "--output-dir", outDir)
	cmd.Env = append(
		os.Environ(),
		"HOME="+cleanHome,
		"XDG_CONFIG_HOME="+filepath.Join(cleanHome, ".config"),
		"LOOMLOOM_DELIVERY_TEST_SERVER="+server.URL+"/loom/v1",
		"LOOMLOOM_DELIVERY_TEST_TOKEN=loopback-token-xyz",
		"LOOMLOOM_NO_UPDATE_CHECK=true",
	)
	var stdout, stderr bytes.Buffer
	cmd.Stdout = &stdout
	cmd.Stderr = &stderr
	if err := cmd.Run(); err != nil {
		t.Fatalf("real binary failed: %v\nstdout=%s\nstderr=%s", err, stdout.String(), stderr.String())
	}
	mu.Lock()
	authHeader := gotAuth
	mu.Unlock()
	if authHeader != "Bearer loopback-token-xyz" {
		t.Fatalf("Authorization=%q want Bearer loopback-token-xyz", authHeader)
	}
	for _, exp := range expected {
		data, err := os.ReadFile(filepath.Join(outDir, exp.filename))
		if err != nil {
			t.Fatalf("missing %s: %v", exp.filename, err)
		}
		if string(data) != exp.content {
			t.Fatalf("%s content mismatch", exp.filename)
		}
	}

	// Non-loopback LOOMLOOM_DELIVERY_TEST_SERVER must NEVER bypass Doctor verification.
	remoteCmd := exec.Command(
		binPath,
		"--server", "https://unverified.example.com/loom/v1",
		"--token", "tok",
		"--output", "json",
		"output", "list", "run-1",
	)
	remoteCmd.Env = append(
		os.Environ(),
		"HOME="+cleanHome,
		"XDG_CONFIG_HOME="+filepath.Join(cleanHome, ".config"),
		"LOOMLOOM_DELIVERY_TEST_SERVER=https://unverified.example.com/loom/v1",
		"LOOMLOOM_NO_UPDATE_CHECK=true",
	)
	remoteOut, remoteErr := remoteCmd.CombinedOutput()
	if remoteErr == nil || !strings.Contains(string(remoteOut), "has not passed LoomLoom Doctor") {
		t.Fatalf("remote server bypassed Doctor! err=%v out=%s", remoteErr, string(remoteOut))
	}
}

// Opt-in external loopback verification hook for running a compiled CLI binary
// against a local Public API + Core gRPC server:
//
//	LOOMLOOM_DELIVERY_TEST_SERVER=http://127.0.0.1:<port>/loom/v1 \
//	LOOMLOOM_DELIVERY_TEST_TOKEN=<bearer-token> \
//	LOOMLOOM_DELIVERY_TEST_RUN_ID=<run-id> \
//	[LOOMLOOM_DELIVERY_TEST_EXPECTED_COUNT=350] \
//	go test -v ./internal/cmd -run TestOutputDownloadExternalLoopbackServer
func TestOutputDownloadExternalLoopbackServer(t *testing.T) {
	server := strings.TrimSpace(os.Getenv("LOOMLOOM_DELIVERY_TEST_SERVER"))
	runID := strings.TrimSpace(os.Getenv("LOOMLOOM_DELIVERY_TEST_RUN_ID"))
	if server == "" || runID == "" {
		t.Skip("external loopback binary verification is opt-in (set LOOMLOOM_DELIVERY_TEST_SERVER and LOOMLOOM_DELIVERY_TEST_RUN_ID)")
	}
	token := strings.TrimSpace(os.Getenv("LOOMLOOM_DELIVERY_TEST_TOKEN"))
	if token == "" {
		token = "test-token"
	}

	binPath := buildTestLoomLoomBinary(t)
	cleanHome := t.TempDir()
	outDir := filepath.Join(t.TempDir(), "external-loopback-outputs")

	baseEnv := append(
		os.Environ(),
		"HOME="+cleanHome,
		"XDG_CONFIG_HOME="+filepath.Join(cleanHome, ".config"),
		"LOOMLOOM_DELIVERY_TEST_SERVER="+server,
		"LOOMLOOM_DELIVERY_TEST_TOKEN="+token,
		"LOOMLOOM_NO_UPDATE_CHECK=true",
	)

	listCmd := exec.Command(binPath, "--server", server, "--token", token, "--output", "json", "output", "list", runID)
	listCmd.Env = baseEnv
	listOut, err := listCmd.CombinedOutput()
	if err != nil {
		t.Fatalf("real binary output list failed: %v\n%s", err, string(listOut))
	}

	dlCmd := exec.Command(binPath, "--server", server, "--token", token, "--output", "json", "output", "download", runID, "--output-dir", outDir)
	dlCmd.Env = baseEnv
	var dlStdout, dlStderr bytes.Buffer
	dlCmd.Stdout = &dlStdout
	dlCmd.Stderr = &dlStderr
	if err := dlCmd.Run(); err != nil {
		t.Fatalf("real binary output download failed: %v\nstdout=%s\nstderr=%s", err, dlStdout.String(), dlStderr.String())
	}

	var result struct {
		Complete        bool `json:"complete"`
		TotalCount      int  `json:"totalCount"`
		DownloadedCount int  `json:"downloadedCount"`
		SkippedCount    int  `json:"skippedCount"`
	}
	if err := json.Unmarshal(dlStdout.Bytes(), &result); err != nil {
		t.Fatalf("decode output download json: %v\n%s", err, dlStdout.String())
	}
	if !result.Complete || result.SkippedCount != 0 || result.DownloadedCount != result.TotalCount {
		t.Fatalf("incomplete external loopback download: %+v", result)
	}
	if rawExpected := strings.TrimSpace(os.Getenv("LOOMLOOM_DELIVERY_TEST_EXPECTED_COUNT")); rawExpected != "" {
		wantCount, err := strconv.Atoi(rawExpected)
		if err != nil {
			t.Fatalf("invalid LOOMLOOM_DELIVERY_TEST_EXPECTED_COUNT=%q: %v", rawExpected, err)
		}
		if result.DownloadedCount != wantCount {
			t.Fatalf("downloaded=%d want %d", result.DownloadedCount, wantCount)
		}
	}
	entries, err := os.ReadDir(outDir)
	if err != nil {
		t.Fatalf("ReadDir: %v", err)
	}
	if len(entries) != result.DownloadedCount {
		t.Fatalf("files on disk=%d want %d", len(entries), result.DownloadedCount)
	}
}
