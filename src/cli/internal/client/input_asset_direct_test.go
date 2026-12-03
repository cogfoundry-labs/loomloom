package client

import (
	"bytes"
	"context"
	"crypto/tls"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
	"net/http"
	"net/http/httptest"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"syscall"
	"testing"
	"time"
)

type directUploadRoundTripFunc func(*http.Request) (*http.Response, error)

func (f directUploadRoundTripFunc) RoundTrip(r *http.Request) (*http.Response, error) {
	return f(r)
}

func directUploadFixture(t *testing.T) (string, string) {
	t.Helper()
	path := filepath.Join(t.TempDir(), "input.txt")
	if err := os.WriteFile(path, []byte("123456789"), 0600); err != nil {
		t.Fatal(err)
	}
	data, err := json.Marshal(directUploadAuthorization{
		Ticket: "private-ticket", UploadURL: "https://storage.example.invalid/private-object?signature=private-signature",
		Headers:         map[string]string{"Content-MD5": "JfnnlDI7RTiF9RgfG2JNCw==", "Content-Length": "9", "Content-Type": "text/plain", "x-oss-object-acl": "private", "x-oss-forbid-overwrite": "true"},
		UploadExpiresAt: time.Now().Add(time.Hour).UTC().Format(time.RFC3339), CompleteExpiresAt: time.Now().Add(24 * time.Hour).UTC().Format(time.RFC3339),
	})
	if err != nil {
		t.Fatal(err)
	}
	return path, string(data)
}

func directUploadTestResponse(status int, body string) *http.Response {
	return &http.Response{StatusCode: status, Header: make(http.Header), Body: io.NopCloser(strings.NewReader(body))}
}

func TestDirectInputAssetUploadSizeLimits(t *testing.T) {
	for _, tc := range []struct {
		name, mime string
		size       int64
		limitMiB   int
	}{
		{"audio above old limit", "audio/mpeg", (10 << 20) + 1, 0},
		{"20 MiB audio", "audio/wav", 20 << 20, 0},
		{"50 MiB audio", "audio/mp4", 50 << 20, 0},
		{"audio too large", "audio/ogg", (50 << 20) + 1, 50},
		{"image too large", "image/png", (10 << 20) + 1, 10},
		{"video too large", "video/mp4", (200 << 20) + 1, 200},
	} {
		t.Run(tc.name, func(t *testing.T) {
			path := filepath.Join(t.TempDir(), "input")
			if err := os.WriteFile(path, nil, 0600); err != nil {
				t.Fatal(err)
			}
			if err := os.Truncate(path, tc.size); err != nil {
				t.Fatal(err)
			}
			c, err := New(Config{BaseURL: "https://api.example.invalid/loom/v1"})
			if err != nil {
				t.Fatal(err)
			}
			calls := 0
			c.httpClient.Transport = directUploadRoundTripFunc(func(r *http.Request) (*http.Response, error) {
				calls++
				defer r.Body.Close()
				if tc.limitMiB != 0 || r.URL.Path != "/loom/v1/inputAssets:initDirectUpload" {
					t.Fatalf("unexpected request: %s", r.URL.Path)
				}
				var metadata struct {
					SizeBytes int64  `json:"sizeBytes"`
					MIMEType  string `json:"mimeType"`
				}
				if err := json.NewDecoder(r.Body).Decode(&metadata); err != nil {
					t.Fatal(err)
				}
				if metadata.SizeBytes != tc.size || metadata.MIMEType != tc.mime {
					t.Fatalf("unexpected metadata: %+v", metadata)
				}
				return directUploadTestResponse(http.StatusBadRequest, `{"error":"fixture stops after size validation"}`), nil
			})
			err = c.UploadInputAsset(context.Background(), path, StreamUploadOptions{Filename: "input", ContentType: tc.mime}, nil)
			if tc.limitMiB != 0 {
				want := fmt.Sprintf("input file exceeds %d MiB limit", tc.limitMiB)
				if err == nil || err.Error() != want || calls != 0 {
					t.Fatalf("error=%v requests=%d, want %q without a request", err, calls, want)
				}
			} else {
				var response RequestError
				if calls != 1 || !errors.As(err, &response) || response.StatusCode != http.StatusBadRequest {
					t.Fatalf("error=%v requests=%d, expected the init fixture response", err, calls)
				}
			}
		})
	}
}

func TestDirectInputAssetUploadUsesPhaseDeadlinesWithoutChangingOtherRequests(t *testing.T) {
	for _, tc := range []struct {
		name                string
		timeout, parent     time.Duration
		init, put, complete time.Duration
		fallback            bool
	}{
		{name: "default", init: 15 * time.Second, put: 65 * time.Minute, complete: 65 * time.Second},
		{name: "explicit 30 seconds", timeout: 30 * time.Second, init: 15 * time.Second, put: 30 * time.Second, complete: 30 * time.Second},
		{name: "explicit longer upload", timeout: 90 * time.Minute, init: 15 * time.Second, put: 90 * time.Minute, complete: 65 * time.Second},
		{name: "parent deadline", parent: 10 * time.Second, init: 10 * time.Second, put: 10 * time.Second, complete: 10 * time.Second},
		{name: "legacy fallback", init: 15 * time.Second, put: 65 * time.Minute, fallback: true},
	} {
		t.Run(tc.name, func(t *testing.T) {
			path, authorization := directUploadFixture(t)
			c, err := New(Config{BaseURL: "https://api.example.invalid/loom/v1", Timeout: tc.timeout})
			if err != nil {
				t.Fatal(err)
			}
			originalClient := c.httpClient
			ordinaryTimeout := c.httpClient.Timeout
			calls := make(map[string]int)
			c.httpClient.Transport = directUploadRoundTripFunc(func(r *http.Request) (*http.Response, error) {
				if r.Body != nil {
					defer r.Body.Close()
					_, _ = io.Copy(io.Discard, r.Body)
				}
				calls[r.URL.Path]++
				var budget time.Duration
				status, body := http.StatusOK, `{"inputAssetId":"ia_result","expiresAt":null}`
				switch r.URL.Path {
				case "/loom/v1/inputAssets:initDirectUpload":
					budget, body = tc.init, authorization
					if tc.fallback {
						status, body = http.StatusNotFound, `{}`
					}
				case "/private-object", "/loom/v1/inputAssets:uploadStream":
					budget = tc.put
				case "/loom/v1/inputAssets:completeDirectUpload":
					budget = tc.complete
				case "/loom/v1/ordinary":
					budget = ordinaryTimeout
				default:
					t.Fatalf("unexpected request %s", r.URL.Path)
				}
				deadline, ok := r.Context().Deadline()
				remaining := time.Until(deadline)
				if !ok || remaining > budget || remaining < budget-time.Second {
					t.Errorf("%s deadline remaining=%s, want approximately %s", r.URL.Path, remaining, budget)
				}
				return directUploadTestResponse(status, body), nil
			})
			ctx := context.Background()
			if tc.parent > 0 {
				var cancel context.CancelFunc
				ctx, cancel = context.WithTimeout(ctx, tc.parent)
				defer cancel()
			}
			var result map[string]any
			if err := c.UploadInputAsset(ctx, path, StreamUploadOptions{Filename: "input.txt", ContentType: "text/plain"}, &result); err != nil {
				t.Fatal(err)
			}
			if result["inputAssetId"] != "ia_result" || calls["/loom/v1/inputAssets:initDirectUpload"] != 1 {
				t.Fatal("upload did not complete through its authorization")
			}
			if tc.fallback {
				if calls["/loom/v1/inputAssets:uploadStream"] != 1 || calls["/private-object"] != 0 {
					t.Fatalf("unexpected fallback requests: %v", calls)
				}
			} else if calls["/private-object"] != 1 || calls["/loom/v1/inputAssets:completeDirectUpload"] != 1 {
				t.Fatalf("unexpected direct requests: %v", calls)
			}
			if c.httpClient != originalClient || c.httpClient.Timeout != ordinaryTimeout {
				t.Fatal("upload changed the shared HTTP client")
			}
			if err := c.GetJSON(context.Background(), "/ordinary", &result); err != nil {
				t.Fatal(err)
			}
		})
	}
}

func TestDirectInputAssetUploadStopsOnTimeoutOrCancellation(t *testing.T) {
	for _, cancelParent := range []bool{false, true} {
		name := "upload timeout"
		if cancelParent {
			name = "parent cancellation"
		}
		t.Run(name, func(t *testing.T) {
			path, authorization := directUploadFixture(t)
			c, err := New(Config{BaseURL: "https://api.example.invalid/loom/v1", Timeout: 100 * time.Millisecond})
			if err != nil {
				t.Fatal(err)
			}
			ctx, cancel := context.WithCancel(t.Context())
			defer cancel()
			puts := 0
			c.httpClient.Transport = directUploadRoundTripFunc(func(r *http.Request) (*http.Response, error) {
				if r.Body != nil {
					defer r.Body.Close()
				}
				if strings.HasSuffix(r.URL.Path, ":initDirectUpload") {
					return directUploadTestResponse(http.StatusOK, authorization), nil
				}
				if r.Method != http.MethodPut {
					t.Fatalf("unexpected request after upload cancellation: %s", r.URL.Path)
				}
				puts++
				if cancelParent {
					cancel()
				}
				<-r.Context().Done()
				return nil, r.Context().Err()
			})
			var result map[string]any
			err = c.UploadInputAsset(ctx, path, StreamUploadOptions{Filename: "input.txt", ContentType: "text/plain"}, &result)
			want := context.DeadlineExceeded
			if cancelParent {
				want = context.Canceled
			}
			if !errors.Is(err, want) || puts != 1 {
				t.Fatalf("error=%v puts=%d, want %v after one PUT", err, puts, want)
			}
		})
	}
}

func TestDirectInputAssetUploadReportsSafeTransportErrorKinds(t *testing.T) {
	for _, tc := range []struct {
		name, kind string
		err        error
	}{
		{"DNS", "dns", &net.DNSError{Err: "private-network-detail", Name: "private-host"}},
		{"certificate", "tls", &tls.CertificateVerificationError{Err: errors.New("private-network-detail")}},
		{"TLS record", "tls", tls.RecordHeaderError{Msg: "private-network-detail"}},
		{"TLS alert", "tls", tls.AlertError(40)},
		{"reset", "connection_reset", &net.OpError{Op: "write", Net: "tcp", Err: syscall.ECONNRESET}},
		{"refused", "connection_refused", &net.OpError{Op: "dial", Net: "tcp", Err: syscall.ECONNREFUSED}},
		{"timeout", "timeout", context.DeadlineExceeded},
		{"canceled", "canceled", context.Canceled},
		{"unknown", "network", errors.New("private-network-detail")},
	} {
		t.Run(tc.name, func(t *testing.T) {
			path, authorization := directUploadFixture(t)
			var logs bytes.Buffer
			c, err := New(Config{BaseURL: "https://api.example.invalid/loom/v1", Token: "private-token", Verbose: true, LogWriter: &logs})
			if err != nil {
				t.Fatal(err)
			}
			c.httpClient.Transport = directUploadRoundTripFunc(func(r *http.Request) (*http.Response, error) {
				if r.Body != nil {
					defer r.Body.Close()
				}
				if strings.HasSuffix(r.URL.Path, ":initDirectUpload") {
					return directUploadTestResponse(http.StatusOK, authorization), nil
				}
				if r.Method != http.MethodPut {
					t.Fatalf("unexpected request after failed upload: %s", r.URL.Path)
				}
				return nil, &url.Error{Op: "Put", URL: r.URL.String(), Err: tc.err}
			})
			var result map[string]any
			err = c.UploadInputAsset(t.Context(), path, StreamUploadOptions{Filename: "input.txt", ContentType: "text/plain"}, &result)
			if err == nil || !strings.Contains(err.Error(), "object upload failed ("+tc.kind+")") {
				t.Fatalf("error=%v, want safe category %s", err, tc.kind)
			}
			if !strings.Contains(logs.String(), "object upload failed error="+tc.kind) {
				t.Fatalf("missing safe failure category in logs: %s", logs.String())
			}
			for _, secret := range []string{"private-token", "private-signature", "private-ticket", "private-object", "private-network-detail", "private-host", "storage.example.invalid"} {
				if strings.Contains(err.Error()+logs.String(), secret) {
					t.Fatal("transport failure leaked sensitive data")
				}
			}
		})
	}
}

func TestDirectInputAssetUploadSeparatesCredentialsAndRetriesCompletion(t *testing.T) {
	for _, retryStatus := range []int{429, 503} {
		t.Run(http.StatusText(retryStatus), func(t *testing.T) {
			data := []byte("123456789")
			path := filepath.Join(t.TempDir(), "input.txt")
			if e := os.WriteFile(path, data, 0600); e != nil {
				t.Fatal(e)
			}
			putCount, completeCount, initCount := 0, 0, 0
			var firstComplete time.Time
			storage := httptest.NewTLSServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
				putCount++
				if r.Method != "PUT" || r.Header.Get("Authorization") != "" || r.Header.Get("Cookie") != "" {
					t.Error("platform credential or wrong method reached OSS")
				}
				if r.Header.Get("Content-MD5") != "JfnnlDI7RTiF9RgfG2JNCw==" || r.Header.Get("x-oss-forbid-overwrite") != "true" || r.Header.Get("x-oss-object-acl") != "private" || r.ContentLength != 9 {
					t.Error("missing upload restrictions")
				}
				body, _ := io.ReadAll(r.Body)
				if !bytes.Equal(data, body) {
					t.Error("wrong bytes")
				}
				w.Header().Set("x-oss-hash-crc64ecma", "11051210869376104954")
			}))
			defer storage.Close()
			api := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
				if r.Header.Get("Authorization") != "Bearer platform-token" {
					t.Error("missing platform auth")
				}
				switch r.URL.Path {
				case "/loom/v1/inputAssets:initDirectUpload":
					initCount++
					var m map[string]any
					if e := json.NewDecoder(r.Body).Decode(&m); e != nil {
						t.Error(e)
					}
					if m["md5"] != "25f9e794323b453885f5181f1b624d0b" || m["crc64"] != "11051210869376104954" || m["sizeBytes"] != float64(9) {
						t.Errorf("wrong metadata: %+v", m)
					}
					_ = json.NewEncoder(w).Encode(directUploadAuthorization{Ticket: "same-ticket", UploadURL: storage.URL + "/fixed-object?signature=private", Headers: map[string]string{"Content-MD5": "JfnnlDI7RTiF9RgfG2JNCw==", "Content-Length": "9", "Content-Type": "text/plain", "x-oss-object-acl": "private", "x-oss-forbid-overwrite": "true"}, UploadExpiresAt: time.Now().Add(time.Hour).UTC().Format(time.RFC3339), CompleteExpiresAt: time.Now().Add(24 * time.Hour).UTC().Format(time.RFC3339)})
				case "/loom/v1/inputAssets:completeDirectUpload":
					completeCount++
					var m map[string]string
					_ = json.NewDecoder(r.Body).Decode(&m)
					if m["ticket"] != "same-ticket" {
						t.Error("ticket changed")
					}
					if completeCount == 1 {
						firstComplete = time.Now()
						if retryStatus == 429 {
							w.Header().Set("Retry-After", "2")
						}
						w.WriteHeader(retryStatus)
						_, _ = w.Write([]byte(`{"error":"temporary"}`))
						return
					}
					minimum := time.Second
					if retryStatus == 429 {
						minimum = 2 * time.Second
					}
					if time.Since(firstComplete) < minimum {
						t.Error("completion retry ignored backoff or Retry-After")
					}
					_, _ = w.Write([]byte(`{"inputAssetId":"ia_result","sizeBytes":9,"uploadedAt":123,"expiresAt":null}`))
				default:
					t.Errorf("unexpected API path %s", r.URL.Path)
					w.WriteHeader(404)
				}
			}))
			defer api.Close()
			var logs bytes.Buffer
			c, e := New(Config{BaseURL: api.URL + "/loom/v1", Token: "platform-token", Timeout: time.Second, Verbose: true, LogWriter: &logs})
			if e != nil {
				t.Fatal(e)
			}
			c.httpClient.Transport = storage.Client().Transport
			var result map[string]any
			if e = c.UploadInputAsset(context.Background(), path, StreamUploadOptions{Filename: "input.txt", ContentType: "text/plain"}, &result); e != nil {
				t.Fatal(e)
			}
			if initCount != 1 || putCount != 1 || completeCount != 2 || result["inputAssetId"] != "ia_result" {
				t.Fatalf("unexpected counts %d/%d/%d or result %+v", initCount, putCount, completeCount, result)
			}
			for _, secret := range []string{"signature=private", "same-ticket", "platform-token"} {
				if bytes.Contains(logs.Bytes(), []byte(secret)) {
					t.Fatalf("sensitive value leaked in logs")
				}
			}
		})
	}
}

func TestDirectCompletionRetryHonorsHTTPDate(t *testing.T) {
	deadline := time.Now().Add(2 * time.Second).Truncate(time.Second)
	if err := waitDirectCompletionRetry(t.Context(), 0, deadline.UTC().Format(http.TimeFormat)); err != nil {
		t.Fatal(err)
	}
	if time.Now().Before(deadline) {
		t.Fatal("retried before the server HTTP date")
	}
}

func TestDirectCompletionRetryCanBeCanceled(t *testing.T) {
	ctx, cancel := context.WithCancel(t.Context())
	defer cancel()
	timer := time.AfterFunc(25*time.Millisecond, cancel)
	defer timer.Stop()
	started := time.Now()
	if err := waitDirectCompletionRetry(ctx, 0, "60"); !errors.Is(err, context.Canceled) {
		t.Fatalf("expected cancellation, got %v", err)
	}
	if time.Since(started) > time.Second {
		t.Fatal("cancellation waited for the retry delay")
	}
}

func TestDirectCompletionRetryDoesNotIgnoreServerDelayBeyondBudget(t *testing.T) {
	ctx, cancel := context.WithTimeout(t.Context(), 100*time.Millisecond)
	defer cancel()
	if err := waitDirectCompletionRetry(ctx, 0, "3600"); !errors.Is(err, context.DeadlineExceeded) {
		t.Fatalf("expected exhausted recovery budget, got %v", err)
	}
}
