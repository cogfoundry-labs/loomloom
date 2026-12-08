package cmd

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"io"
	"mime"
	neturl "net/url"
	"os"
	"path"
	"path/filepath"
	"strconv"
	"strings"
	"time"

	"github.com/spf13/cobra"
)

type deliverableSlot struct {
	Key  string `json:"key"`
	Name string `json:"name"`
	Type string `json:"type"`
}

type deliverableItem struct {
	ID             string    `json:"id"`
	OutputID       string    `json:"outputId,omitempty"`
	TaskID         string    `json:"taskId,omitempty"`
	Label          string    `json:"label,omitempty"`
	OutputKey      string    `json:"outputKey,omitempty"`
	SourceRowIndex flexInt   `json:"sourceRowIndex"`
	Ordinal        flexInt   `json:"ordinal"`
	Kind           string    `json:"kind"`
	MimeType       string    `json:"mimeType"`
	ValueType      string    `json:"valueType,omitempty"`
	InlineText     string    `json:"inlineText,omitempty"`
	ValueJSON      string    `json:"valueJson,omitempty"`
	AccessURL      string    `json:"accessUrl,omitempty"`
	SizeBytes      flexInt64 `json:"sizeBytes,omitempty"`
	SHA256         string    `json:"sha256,omitempty"`

	hasInlineText bool
	hasValueJSON  bool
	rawValue      json.RawMessage
}

func (d *deliverableItem) UnmarshalJSON(data []byte) error {
	type alias struct {
		ID             string          `json:"id"`
		OutputID       string          `json:"outputId"`
		TaskID         string          `json:"taskId"`
		Label          string          `json:"label"`
		OutputKey      string          `json:"outputKey"`
		SourceRowIndex flexInt         `json:"sourceRowIndex"`
		Ordinal        flexInt         `json:"ordinal"`
		Kind           string          `json:"kind"`
		MimeType       string          `json:"mimeType"`
		ValueType      string          `json:"valueType"`
		InlineText     *string         `json:"inlineText"`
		ValueJSON      json.RawMessage `json:"valueJson"`
		Value          json.RawMessage `json:"value"`
		AccessURL      string          `json:"accessUrl"`
		SizeBytes      flexInt64       `json:"sizeBytes"`
		SHA256         string          `json:"sha256"`
	}
	var parsed alias
	if err := json.Unmarshal(data, &parsed); err != nil {
		return err
	}

	id := strings.TrimSpace(parsed.ID)
	outputID := strings.TrimSpace(parsed.OutputID)
	if id == "" {
		id = outputID
	}

	*d = deliverableItem{
		ID:             id,
		OutputID:       outputID,
		TaskID:         strings.TrimSpace(parsed.TaskID),
		Label:          parsed.Label,
		OutputKey:      strings.TrimSpace(parsed.OutputKey),
		SourceRowIndex: parsed.SourceRowIndex,
		Ordinal:        parsed.Ordinal,
		Kind:           strings.TrimSpace(parsed.Kind),
		MimeType:       strings.TrimSpace(parsed.MimeType),
		ValueType:      strings.TrimSpace(parsed.ValueType),
		AccessURL:      strings.TrimSpace(parsed.AccessURL),
		SizeBytes:      parsed.SizeBytes,
		SHA256:         strings.TrimSpace(parsed.SHA256),
	}

	if parsed.InlineText != nil {
		d.InlineText = *parsed.InlineText
		d.hasInlineText = true
	}

	if trimmed := bytes.TrimSpace(parsed.ValueJSON); len(trimmed) > 0 && string(trimmed) != "null" {
		if trimmed[0] == '"' {
			var rawJSONText string
			if err := json.Unmarshal(trimmed, &rawJSONText); err != nil {
				return fmt.Errorf("parse deliverable valueJson string: %w", err)
			}
			if rawJSONText != "" {
				d.ValueJSON = rawJSONText
				d.hasValueJSON = true
			}
		} else {
			d.ValueJSON = string(trimmed)
			d.hasValueJSON = true
		}
	}

	if trimmedVal := bytes.TrimSpace(parsed.Value); len(trimmedVal) > 0 && string(trimmedVal) != "null" {
		d.rawValue = append(json.RawMessage(nil), trimmedVal...)
	}

	return nil
}

type listRunOutputsResponse struct {
	Items              []deliverableItem `json:"items"`
	TotalCount         flexInt           `json:"totalCount"`
	NextPageToken      string            `json:"nextPageToken"`
	OutputScope        string            `json:"outputScope,omitempty"`
	CollectionComplete bool              `json:"collectionComplete"`
	RunStatus          string            `json:"runStatus,omitempty"`
	FailedRowCount     flexInt           `json:"failedRowCount"`
	Reasons            []string          `json:"reasons,omitempty"`
}

func (r *listRunOutputsResponse) UnmarshalJSON(data []byte) error {
	type alias struct {
		Items              []deliverableItem `json:"items"`
		Outputs            []deliverableItem `json:"outputs"`
		TotalCount         flexInt           `json:"totalCount"`
		NextPageToken      string            `json:"nextPageToken"`
		OutputScope        string            `json:"outputScope"`
		CollectionComplete bool              `json:"collectionComplete"`
		RunStatus          string            `json:"runStatus"`
		FailedRowCount     flexInt           `json:"failedRowCount"`
		Reasons            []string          `json:"reasons"`
	}
	var parsed alias
	if err := json.Unmarshal(data, &parsed); err != nil {
		return err
	}
	r.Items = parsed.Items
	if len(r.Items) == 0 && len(parsed.Outputs) > 0 {
		r.Items = parsed.Outputs
	}
	if r.Items == nil {
		r.Items = []deliverableItem{}
	}
	r.TotalCount = parsed.TotalCount
	r.NextPageToken = parsed.NextPageToken
	r.OutputScope = parsed.OutputScope
	r.CollectionComplete = parsed.CollectionComplete
	r.RunStatus = parsed.RunStatus
	r.FailedRowCount = parsed.FailedRowCount
	r.Reasons = parsed.Reasons
	return nil
}

func newOutputCmd(opts *rootOptions) *cobra.Command {
	cmd := &cobra.Command{
		Use:   "output",
		Short: "List and download declared run deliverables",
	}

	cmd.AddCommand(
		newOutputListCmd(opts),
		newOutputDownloadCmd(opts),
	)
	return cmd
}

func normalizeOutputScope(raw string) (string, error) {
	scope := strings.ToLower(strings.TrimSpace(raw))
	if scope == "" {
		return "results", nil
	}
	switch scope {
	case "results", "all":
		return scope, nil
	default:
		return "", fmt.Errorf("invalid --scope %q: use results or all", raw)
	}
}

func newOutputListCmd(opts *rootOptions) *cobra.Command {
	var (
		scope     string
		pageSize  int
		pageToken string
	)

	cmd := &cobra.Command{
		Use:   "list <run-id>",
		Short: "List deliverables for one run",
		Args:  cobra.ExactArgs(1),
		RunE: func(cmd *cobra.Command, args []string) error {
			runID := strings.TrimSpace(args[0])
			if runID == "" {
				return fmt.Errorf("run ID is required")
			}
			normalizedScope, err := normalizeOutputScope(scope)
			if err != nil {
				return err
			}
			if pageSize <= 0 {
				return fmt.Errorf("--page-size must be greater than 0")
			}

			httpClient, err := newHTTPClient(opts)
			if err != nil {
				return err
			}
			ctx, cancel := context.WithTimeout(cmd.Context(), opts.timeout)
			defer cancel()

			query := neturl.Values{}
			query.Set("outputScope", normalizedScope)
			query.Set("valueEncoding", "rawJson")
			query.Set("pageSize", strconv.Itoa(pageSize))
			if trimmedToken := strings.TrimSpace(pageToken); trimmedToken != "" {
				query.Set("pageToken", trimmedToken)
			}

			var resp listRunOutputsResponse
			endpoint := "/users/me/runs/" + neturl.PathEscape(runID) + "/outputs"
			if err := httpClient.GetJSONWithQuery(ctx, endpoint, query, &resp); err != nil {
				return err
			}

			if opts.output == "json" {
				enc := json.NewEncoder(cmd.OutOrStdout())
				enc.SetIndent("", "  ")
				return enc.Encode(resp)
			}
			return printDeliverableList(cmd.OutOrStdout(), resp)
		},
	}

	cmd.Flags().StringVar(&scope, "scope", "results", "Output scope: results|all")
	cmd.Flags().IntVar(&pageSize, "page-size", 50, "Page size")
	cmd.Flags().StringVar(&pageToken, "page-token", "", "Pagination token returned by the previous call")
	return cmd
}

func printDeliverableList(w io.Writer, resp listRunOutputsResponse) error {
	tw := newTabWriter(w)
	if _, err := fmt.Fprintln(tw, "id\trow\toutput_key\tordinal\tkind\tmime_type\tsize_bytes\tcarrier"); err != nil {
		return err
	}
	for _, item := range resp.Items {
		carrier := "-"
		switch {
		case item.AccessURL != "":
			carrier = "download_url"
		case item.InlineText != "" || (strings.EqualFold(item.Kind, "value") && normalizeMediaType(item.MimeType) == "text/plain" && item.hasInlineText):
			carrier = "inline_text"
		case item.hasValueJSON || len(item.rawValue) > 0:
			carrier = "value_json"
		}
		outputKey := item.OutputKey
		if outputKey == "" {
			outputKey = "-"
		}
		if _, err := fmt.Fprintf(
			tw,
			"%s\t%d\t%s\t%d\t%s\t%s\t%d\t%s\n",
			item.ID,
			int(item.SourceRowIndex),
			outputKey,
			int(item.Ordinal),
			item.Kind,
			item.MimeType,
			int64(item.SizeBytes),
			carrier,
		); err != nil {
			return err
		}
	}
	if err := tw.Flush(); err != nil {
		return err
	}
	_, err := fmt.Fprintf(
		w,
		"run_status\t%s\ncollection_complete\t%t\nfailed_row_count\t%d\ntotal_count\t%d\nnext_page_token\t%s\n",
		displayRunStatus(resp.RunStatus),
		resp.CollectionComplete,
		int(resp.FailedRowCount),
		int(resp.TotalCount),
		resp.NextPageToken,
	)
	return err
}

func newOutputDownloadCmd(opts *rootOptions) *cobra.Command {
	var (
		outputDir       string
		scope           string
		allowIncomplete bool
		downloadTimeout time.Duration
	)

	cmd := &cobra.Command{
		Use:   "download <run-id>",
		Short: "Download deliverables (files and values) for one run",
		Args:  cobra.ExactArgs(1),
		RunE: func(cmd *cobra.Command, args []string) error {
			runID := strings.TrimSpace(args[0])
			if runID == "" {
				return fmt.Errorf("run ID is required")
			}
			normalizedScope, err := normalizeOutputScope(scope)
			if err != nil {
				return err
			}
			if downloadTimeout <= 0 {
				return fmt.Errorf("--download-timeout must be greater than 0")
			}

			httpClient, err := newHTTPClient(opts)
			if err != nil {
				return err
			}

			baseDir := strings.TrimSpace(outputDir)
			if baseDir == "" {
				baseDir = "outputs-" + sanitizeFilenameToken(runID)
			}
			absBaseDir, err := filepath.Abs(baseDir)
			if err != nil {
				return fmt.Errorf("resolve output directory: %w", err)
			}

			const downloadPageSize = 200
			endpoint := "/users/me/runs/" + neturl.PathEscape(runID) + "/outputs"

			allItems := make([]deliverableItem, 0)
			seenTokens := map[string]bool{"": true}
			seenIDs := make(map[string]bool)

			var (
				pageToken          string
				pageIndex          int
				totalCount         int
				collectionComplete = true
				failedRowCount     int
				runStatus          string
				reasons            []string
			)

			for {
				query := neturl.Values{}
				query.Set("outputScope", normalizedScope)
				query.Set("valueEncoding", "rawJson")
				query.Set("pageSize", strconv.Itoa(downloadPageSize))
				if pageToken != "" {
					query.Set("pageToken", pageToken)
				}

				reqCtx, cancel := context.WithTimeout(cmd.Context(), opts.timeout)
				var pageResp listRunOutputsResponse
				err := httpClient.GetJSONWithQuery(reqCtx, endpoint, query, &pageResp)
				cancel()
				if err != nil {
					return err
				}

				if pageIndex == 0 {
					totalCount = int(pageResp.TotalCount)
					collectionComplete = pageResp.CollectionComplete
					failedRowCount = int(pageResp.FailedRowCount)
					runStatus = strings.TrimSpace(pageResp.RunStatus)
					reasons = append(reasons, pageResp.Reasons...)
				} else {
					if !pageResp.CollectionComplete {
						collectionComplete = false
					}
					if int(pageResp.FailedRowCount) > failedRowCount {
						failedRowCount = int(pageResp.FailedRowCount)
					}
					if strings.TrimSpace(pageResp.RunStatus) != "" {
						runStatus = strings.TrimSpace(pageResp.RunStatus)
					}
					for _, reason := range pageResp.Reasons {
						if !containsString(reasons, reason) {
							reasons = append(reasons, reason)
						}
					}
					if int(pageResp.TotalCount) != totalCount {
						if !allowIncomplete {
							return fmt.Errorf(
								"output download failed for run %s: totalCount changed across pages (%d -> %d)",
								runID,
								totalCount,
								int(pageResp.TotalCount),
							)
						}
						if int(pageResp.TotalCount) > totalCount {
							totalCount = int(pageResp.TotalCount)
						}
						collectionComplete = false
					}
				}

				nextToken := strings.TrimSpace(pageResp.NextPageToken)
				if nextToken != "" {
					if len(pageResp.Items) == 0 {
						return fmt.Errorf(
							"output download failed for run %s: empty page returned with non-empty nextPageToken %q",
							runID,
							nextToken,
						)
					}
					if seenTokens[nextToken] {
						return fmt.Errorf(
							"output download failed for run %s: pagination cycle detected (repeated nextPageToken %q)",
							runID,
							nextToken,
						)
					}
				}

				for idx, item := range pageResp.Items {
					if item.ID == "" {
						return fmt.Errorf(
							"output download failed for run %s: deliverable at index %d is missing id",
							runID,
							len(allItems)+idx,
						)
					}
					if seenIDs[item.ID] {
						return fmt.Errorf(
							"output download failed for run %s: duplicate deliverable id %q across pages",
							runID,
							item.ID,
						)
					}
					if int(item.SourceRowIndex) < 0 {
						return fmt.Errorf(
							"output download failed for run %s: deliverable %q has negative sourceRowIndex %d",
							runID,
							item.ID,
							int(item.SourceRowIndex),
						)
					}
					seenIDs[item.ID] = true
				}
				allItems = append(allItems, pageResp.Items...)
				pageIndex++

				if nextToken == "" {
					break
				}
				seenTokens[nextToken] = true
				pageToken = nextToken
			}

			incompleteMeta := !collectionComplete || failedRowCount > 0 || len(allItems) != totalCount
			if !allowIncomplete && incompleteMeta {
				return fmt.Errorf(
					"output download failed for run %s: deliverables are incomplete (runStatus=%s, collectionComplete=%t, failedRowCount=%d, received=%d, totalCount=%d%s); pass --allow-incomplete to save partial outputs",
					runID,
					displayRunStatus(runStatus),
					collectionComplete,
					failedRowCount,
					len(allItems),
					totalCount,
					formatReasonsSuffix(reasons),
				)
			}

			if !allowIncomplete {
				for _, item := range allItems {
					if !hasDeliverableCarrier(item) {
						return fmt.Errorf(
							"output download failed for run %s: deliverable %s (row=%d, outputKey=%q, ordinal=%d, kind=%s) has neither inline content nor download URL (runStatus=%s, collectionComplete=%t, failedRowCount=%d, received=%d, totalCount=%d)",
							runID,
							item.ID,
							int(item.SourceRowIndex),
							item.OutputKey,
							int(item.Ordinal),
							item.Kind,
							displayRunStatus(runStatus),
							collectionComplete,
							failedRowCount,
							len(allItems),
							totalCount,
						)
					}
				}
			}

			filenames := deliverableDownloadFilenames(allItems, normalizedScope)

			dirExisted := true
			if _, statErr := os.Stat(absBaseDir); os.IsNotExist(statErr) {
				dirExisted = false
			}
			if err := os.MkdirAll(absBaseDir, 0o755); err != nil {
				return fmt.Errorf("create output directory %s: %w", absBaseDir, err)
			}

			type stagedWrite struct {
				tempPath   string
				targetPath string
			}
			staged := make([]stagedWrite, 0, len(allItems))
			committed := false
			defer func() {
				if committed {
					return
				}
				for _, s := range staged {
					_ = os.Remove(s.tempPath)
				}
				if !dirExisted {
					_ = os.Remove(absBaseDir)
				}
			}()

			downloads := make([]map[string]any, 0, len(allItems))
			skippedCount := 0

			for index, item := range allItems {
				filename := filenames[index]
				targetPath := filepath.Join(absBaseDir, filename)

				data, resolveErr := resolveDeliverableData(cmd.Context(), item, downloadTimeout)
				if resolveErr != nil {
					if !allowIncomplete {
						return fmt.Errorf(
							"output download failed for run %s (runStatus=%s, collectionComplete=%t, failedRowCount=%d, received=%d, totalCount=%d): %w",
							runID,
							displayRunStatus(runStatus),
							collectionComplete,
							failedRowCount,
							len(allItems),
							totalCount,
							resolveErr,
						)
					}
					skippedCount++
					_, _ = fmt.Fprintf(cmd.ErrOrStderr(), "warning: skipping inaccessible deliverable: %v\n", resolveErr)
					continue
				}

				if !allowIncomplete {
					tempPath, err := stageTempFile(absBaseDir, data, 0o644)
					if err != nil {
						return fmt.Errorf("stage deliverable %s: %w", filename, err)
					}
					staged = append(staged, stagedWrite{tempPath: tempPath, targetPath: targetPath})
				} else {
					if err := writeFileAtomic(targetPath, data, 0o644); err != nil {
						return fmt.Errorf("write deliverable %s: %w", filename, err)
					}
				}

				opts.debugf(
					"output download: prepared id=%s output_key=%s row=%d ordinal=%d filename=%s size_bytes=%d",
					item.ID,
					item.OutputKey,
					int(item.SourceRowIndex),
					int(item.Ordinal),
					filename,
					len(data),
				)

				entry := map[string]any{
					"id":             item.ID,
					"outputKey":      item.OutputKey,
					"sourceRowIndex": int(item.SourceRowIndex),
					"ordinal":        int(item.Ordinal),
					"kind":           item.Kind,
					"mimeType":       item.MimeType,
					"filename":       filename,
					"path":           targetPath,
					"bytes":          len(data),
				}
				if item.SHA256 != "" {
					entry["sha256"] = item.SHA256
				}
				downloads = append(downloads, entry)
			}

			if !allowIncomplete {
				for _, s := range staged {
					if err := os.Rename(s.tempPath, s.targetPath); err != nil {
						return fmt.Errorf("commit deliverable %s: %w", filepath.Base(s.targetPath), err)
					}
				}
			}
			committed = true

			complete := !incompleteMeta && skippedCount == 0
			if !complete {
				_, _ = fmt.Fprintf(
					cmd.ErrOrStderr(),
					"warning: incomplete deliverable download for run %s (runStatus=%s, collectionComplete=%t, failedRowCount=%d, downloaded=%d, totalCount=%d, skippedCount=%d)\n",
					runID,
					displayRunStatus(runStatus),
					collectionComplete,
					failedRowCount,
					len(downloads),
					totalCount,
					skippedCount,
				)
			}

			result := map[string]any{
				"runId":              runID,
				"scope":              normalizedScope,
				"outputDir":          absBaseDir,
				"runStatus":          runStatus,
				"complete":           complete,
				"collectionComplete": collectionComplete,
				"failedRowCount":     failedRowCount,
				"totalCount":         totalCount,
				"downloadedCount":    len(downloads),
				"skippedCount":       skippedCount,
				"downloads":          downloads,
			}
			if opts.output == "json" {
				enc := json.NewEncoder(cmd.OutOrStdout())
				enc.SetIndent("", "  ")
				return enc.Encode(result)
			}

			tw := newTabWriter(cmd.OutOrStdout())
			if _, err := fmt.Fprintln(tw, "id\trow\toutput_key\tordinal\tkind\tmime_type\tpath\tbytes"); err != nil {
				return err
			}
			for _, entry := range downloads {
				outKey, _ := entry["outputKey"].(string)
				if outKey == "" {
					outKey = "-"
				}
				if _, err := fmt.Fprintf(
					tw,
					"%v\t%v\t%s\t%v\t%v\t%v\t%v\t%v\n",
					entry["id"],
					entry["sourceRowIndex"],
					outKey,
					entry["ordinal"],
					entry["kind"],
					entry["mimeType"],
					entry["path"],
					entry["bytes"],
				); err != nil {
					return err
				}
			}
			if err := tw.Flush(); err != nil {
				return err
			}
			_, err = fmt.Fprintf(
				cmd.OutOrStdout(),
				"complete\t%t\ndownloaded\t%d/%d\nfailed_row_count\t%d\nskipped_count\t%d\n",
				complete,
				len(downloads),
				totalCount,
				failedRowCount,
				skippedCount,
			)
			return err
		},
	}

	cmd.Flags().StringVarP(&outputDir, "output-dir", "d", "", "Directory to save deliverables into")
	cmd.Flags().StringVar(&scope, "scope", "results", "Output scope: results|all")
	cmd.Flags().BoolVar(&allowIncomplete, "allow-incomplete", false, "Save accessible deliverables even when run or collection is incomplete")
	cmd.Flags().DurationVar(&downloadTimeout, "download-timeout", 5*time.Minute, "Timeout per individual file download")
	return cmd
}

func hasDeliverableCarrier(item deliverableItem) bool {
	kind := strings.ToLower(strings.TrimSpace(item.Kind))
	mediaType := normalizeMediaType(item.MimeType)
	if kind == "value" {
		if item.InlineText != "" || item.hasValueJSON || len(item.rawValue) > 0 {
			return true
		}
		return mediaType == "text/plain" && item.hasInlineText
	}
	return item.InlineText != "" || strings.TrimSpace(item.AccessURL) != "" || item.hasValueJSON
}

func resolveDeliverableData(ctx context.Context, item deliverableItem, downloadTimeout time.Duration) ([]byte, error) {
	kind := strings.ToLower(strings.TrimSpace(item.Kind))
	mediaType := normalizeMediaType(item.MimeType)

	if kind == "value" {
		if item.InlineText != "" {
			return []byte(item.InlineText), nil
		}
		if item.hasValueJSON {
			if mediaType == "text/plain" {
				var text string
				if err := json.Unmarshal([]byte(item.ValueJSON), &text); err == nil {
					return []byte(text), nil
				}
			}
			return []byte(item.ValueJSON), nil
		}
		if len(item.rawValue) > 0 {
			if mediaType == "text/plain" {
				var text string
				if err := json.Unmarshal(item.rawValue, &text); err == nil {
					return []byte(text), nil
				}
			}
			return append([]byte(nil), item.rawValue...), nil
		}
		if mediaType == "text/plain" && item.hasInlineText {
			return []byte(item.InlineText), nil
		}
		return nil, fmt.Errorf(
			"deliverable %s (row=%d, outputKey=%q, ordinal=%d, kind=%s) has no accessible value content",
			item.ID,
			int(item.SourceRowIndex),
			item.OutputKey,
			int(item.Ordinal),
			item.Kind,
		)
	}

	if item.InlineText != "" {
		return []byte(item.InlineText), nil
	}
	if accessURL := strings.TrimSpace(item.AccessURL); accessURL != "" {
		dlCtx, cancel := context.WithTimeout(ctx, downloadTimeout)
		defer cancel()
		data, err := downloadURL(dlCtx, accessURL)
		if err != nil {
			return nil, fmt.Errorf(
				"deliverable %s (row=%d, outputKey=%q, ordinal=%d) download failed: %w",
				item.ID,
				int(item.SourceRowIndex),
				item.OutputKey,
				int(item.Ordinal),
				err,
			)
		}
		return data, nil
	}
	if item.hasValueJSON {
		return []byte(item.ValueJSON), nil
	}
	return nil, fmt.Errorf(
		"deliverable %s (row=%d, outputKey=%q, ordinal=%d, kind=%s) has neither inline content nor download URL",
		item.ID,
		int(item.SourceRowIndex),
		item.OutputKey,
		int(item.Ordinal),
		item.Kind,
	)
}

func deliverableDownloadFilenames(items []deliverableItem, _ string) []string {
	if len(items) == 0 {
		return nil
	}

	maxRowIndex := 0
	for _, item := range items {
		if int(item.SourceRowIndex) > maxRowIndex {
			maxRowIndex = int(item.SourceRowIndex)
		}
	}
	rowWidth := max(4, len(strconv.Itoa(maxRowIndex+1)))

	type slotKey struct {
		rowIndex  int
		outputKey string
	}
	slotCounts := make(map[slotKey]int, len(items))
	sanitizedKeys := make([]string, len(items))
	for i, item := range items {
		if rawKey := strings.TrimSpace(item.OutputKey); rawKey != "" {
			cleanKey := sanitizeFilenameToken(rawKey)
			sanitizedKeys[i] = cleanKey
			slotCounts[slotKey{rowIndex: int(item.SourceRowIndex), outputKey: cleanKey}]++
		}
	}

	filenames := make([]string, len(items))
	nameCounts := make(map[string]int, len(items))
	for i, item := range items {
		rowNumber := int(item.SourceRowIndex) + 1
		if rowNumber < 1 {
			rowNumber = 1
		}
		rowPrefix := fmt.Sprintf("row-%0*d", rowWidth, rowNumber)
		ext := staticExtensionForDeliverable(item)

		var name string
		if cleanKey := sanitizedKeys[i]; cleanKey != "" {
			count := slotCounts[slotKey{rowIndex: int(item.SourceRowIndex), outputKey: cleanKey}]
			ordinal := int(item.Ordinal)
			if count == 1 && ordinal == 0 {
				name = fmt.Sprintf("%s_%s%s", rowPrefix, cleanKey, ext)
			} else {
				displayOrdinal := ordinal + 1
				if displayOrdinal < 1 {
					displayOrdinal = 1
				}
				name = fmt.Sprintf("%s_%s_%02d%s", rowPrefix, cleanKey, displayOrdinal, ext)
			}
		} else {
			name = fmt.Sprintf("%s_item-%s%s", rowPrefix, sanitizeFilenameToken(item.ID), ext)
		}

		filenames[i] = name
		nameCounts[name]++
	}

	for i, item := range items {
		name := filenames[i]
		if nameCounts[name] < 2 {
			continue
		}
		ext := filepath.Ext(name)
		stem := strings.TrimSuffix(name, ext)
		filenames[i] = fmt.Sprintf("%s_%s%s", stem, sanitizeFilenameToken(item.ID), ext)
	}

	return filenames
}

var staticMIMEExtensions = map[string]string{
	"text/plain":       ".txt",
	"text/markdown":    ".md",
	"text/x-markdown":  ".md",
	"text/csv":         ".csv",
	"text/html":        ".html",
	"application/json": ".json",
	"application/pdf":  ".pdf",
	"image/png":        ".png",
	"image/jpeg":       ".jpg",
	"image/jpg":        ".jpg",
	"image/webp":       ".webp",
	"image/gif":        ".gif",
	"image/svg+xml":    ".svg",
	"video/mp4":        ".mp4",
	"video/webm":       ".webm",
	"audio/mpeg":       ".mp3",
	"audio/wav":        ".wav",
	"audio/x-wav":      ".wav",
	"audio/mp4":        ".m4a",
	"audio/x-m4a":      ".m4a",
}

func normalizeMediaType(raw string) string {
	trimmed := strings.TrimSpace(raw)
	if trimmed == "" {
		return ""
	}
	mediaType, _, err := mime.ParseMediaType(trimmed)
	if err != nil {
		if semi := strings.IndexByte(trimmed, ';'); semi >= 0 {
			trimmed = trimmed[:semi]
		}
		return strings.ToLower(strings.TrimSpace(trimmed))
	}
	return strings.ToLower(strings.TrimSpace(mediaType))
}

func staticExtensionForMIME(mimeType string) (string, bool) {
	mediaType := normalizeMediaType(mimeType)
	if mediaType == "" {
		return "", false
	}
	if ext, ok := staticMIMEExtensions[mediaType]; ok {
		return ext, true
	}
	if strings.HasSuffix(mediaType, "+json") {
		return ".json", true
	}
	return "", false
}

func staticExtensionForDeliverable(item deliverableItem) string {
	if ext, ok := staticExtensionForMIME(item.MimeType); ok {
		return ext
	}
	if ext, ok := safeURLPathExtension(item.AccessURL); ok {
		return ext
	}
	if strings.EqualFold(item.Kind, "value") {
		switch strings.ToLower(strings.TrimSpace(item.ValueType)) {
		case "text":
			return ".txt"
		case "data":
			return ".json"
		}
	}
	return ".bin"
}

func safeURLPathExtension(rawURL string) (string, bool) {
	trimmed := strings.TrimSpace(rawURL)
	if trimmed == "" {
		return "", false
	}
	parsed, err := neturl.Parse(trimmed)
	if err != nil || parsed.Path == "" {
		return "", false
	}
	base := path.Base(parsed.Path)
	if base == "" || base == "." || base == "/" {
		return "", false
	}
	ext := strings.ToLower(path.Ext(base))
	if len(ext) < 2 || len(ext) > 10 || ext[0] != '.' {
		return "", false
	}
	for i := 1; i < len(ext); i++ {
		ch := ext[i]
		if !((ch >= 'a' && ch <= 'z') || (ch >= '0' && ch <= '9')) {
			return "", false
		}
	}
	return ext, true
}

func sanitizeFilenameToken(raw string) string {
	trimmed := strings.TrimSpace(raw)
	if trimmed == "" {
		return "item"
	}
	var b strings.Builder
	b.Grow(len(trimmed))
	lastUnderscore := false
	for _, r := range trimmed {
		switch {
		case (r >= 'a' && r <= 'z') || (r >= 'A' && r <= 'Z') || (r >= '0' && r <= '9') || r == '-':
			b.WriteRune(r)
			lastUnderscore = false
		case r == '_':
			b.WriteRune('_')
			lastUnderscore = true
		default:
			if !lastUnderscore {
				b.WriteRune('_')
				lastUnderscore = true
			}
		}
	}
	cleaned := strings.Trim(b.String(), "._ ")
	if cleaned == "" {
		return "item"
	}
	return cleaned
}

func stageTempFile(dir string, data []byte, perm os.FileMode) (string, error) {
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return "", err
	}
	tmp, err := os.CreateTemp(dir, ".loomloom-tmp-*")
	if err != nil {
		return "", err
	}
	tmpName := tmp.Name()
	success := false
	defer func() {
		if !success {
			_ = tmp.Close()
			_ = os.Remove(tmpName)
		}
	}()
	if _, err := tmp.Write(data); err != nil {
		return "", err
	}
	if err := tmp.Chmod(perm); err != nil {
		return "", err
	}
	if err := tmp.Close(); err != nil {
		return "", err
	}
	success = true
	return tmpName, nil
}

func writeFileAtomic(targetPath string, data []byte, perm os.FileMode) error {
	dir := filepath.Dir(targetPath)
	tmpName, err := stageTempFile(dir, data, perm)
	if err != nil {
		return err
	}
	if err := os.Rename(tmpName, targetPath); err != nil {
		_ = os.Remove(tmpName)
		return err
	}
	return nil
}

func displayRunStatus(status string) string {
	trimmed := strings.TrimSpace(status)
	if trimmed == "" {
		return "unknown"
	}
	return trimmed
}

func formatReasonsSuffix(reasons []string) string {
	if len(reasons) == 0 {
		return ""
	}
	return fmt.Sprintf(", reasons=%s", strings.Join(reasons, "|"))
}

func containsString(items []string, candidate string) bool {
	for _, item := range items {
		if item == candidate {
			return true
		}
	}
	return false
}
