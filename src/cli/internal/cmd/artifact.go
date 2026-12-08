package cmd

import (
	"context"
	"encoding/json"
	"fmt"
	"net/url"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"time"

	"github.com/spf13/cobra"
)

func newArtifactCmd(opts *rootOptions) *cobra.Command {
	cmd := &cobra.Command{
		Use:   "artifact",
		Short: "List and download low-level storage artifacts (diagnostic)",
	}

	cmd.AddCommand(
		newArtifactListCmd(opts),
		newArtifactDownloadCmd(opts),
	)
	return cmd
}

func newArtifactListCmd(opts *rootOptions) *cobra.Command {
	var (
		pageSize  int
		pageToken string
	)

	cmd := &cobra.Command{
		Use:   "list <run-id>",
		Short: "List low-level storage artifacts for one run",
		Args:  cobra.ExactArgs(1),
		RunE: func(cmd *cobra.Command, args []string) error {
			runID := strings.TrimSpace(args[0])
			if runID == "" {
				return fmt.Errorf("run ID is required")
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

			query := url.Values{}
			query.Set("pageSize", strconv.Itoa(pageSize))
			if trimmedToken := strings.TrimSpace(pageToken); trimmedToken != "" {
				query.Set("pageToken", trimmedToken)
			}

			var resp listRunArtifactsResponse
			if err := httpClient.GetJSONWithQuery(ctx, "/users/me/runs/"+url.PathEscape(runID)+"/artifacts", query, &resp); err != nil {
				return err
			}

			if opts.output == "json" {
				enc := json.NewEncoder(cmd.OutOrStdout())
				enc.SetIndent("", "  ")
				return enc.Encode(resp)
			}
			return printArtifacts(cmd.OutOrStdout(), resp.Artifacts)
		},
	}
	cmd.Flags().IntVar(&pageSize, "page-size", 50, "Page size")
	cmd.Flags().StringVar(&pageToken, "page-token", "", "Pagination token returned by the previous call")
	return cmd
}

func newArtifactDownloadCmd(opts *rootOptions) *cobra.Command {
	var (
		outputDir       string
		downloadTimeout time.Duration
		allowIncomplete bool
	)

	cmd := &cobra.Command{
		Use:   "download <run-id>",
		Short: "Download low-level storage artifacts for one run",
		Args:  cobra.ExactArgs(1),
		RunE: func(cmd *cobra.Command, args []string) error {
			runID := strings.TrimSpace(args[0])
			if runID == "" {
				return fmt.Errorf("run ID is required")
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
				baseDir = "artifacts-" + sanitizeFilenameToken(runID)
			}
			absBaseDir, err := filepath.Abs(baseDir)
			if err != nil {
				return fmt.Errorf("resolve output directory: %w", err)
			}

			const downloadPageSize = 200
			endpoint := "/users/me/runs/" + url.PathEscape(runID) + "/artifacts"

			allArtifacts := make([]artifactEntry, 0)
			seenTokens := map[string]bool{"": true}
			seenIDs := make(map[string]bool)

			var (
				pageToken  string
				pageIndex  int
				totalCount int
			)

			for {
				query := url.Values{}
				query.Set("pageSize", strconv.Itoa(downloadPageSize))
				if pageToken != "" {
					query.Set("pageToken", pageToken)
				}

				ctx, cancel := context.WithTimeout(cmd.Context(), opts.timeout)
				var resp listRunArtifactsResponse
				err := httpClient.GetJSONWithQuery(ctx, endpoint, query, &resp)
				cancel()
				if err != nil {
					return err
				}

				if pageIndex == 0 {
					totalCount = int(resp.TotalCount)
				} else if int(resp.TotalCount) > 0 && totalCount > 0 && int(resp.TotalCount) != totalCount {
					if !allowIncomplete {
						return fmt.Errorf(
							"artifact download failed for run %s: totalCount changed across pages (%d -> %d)",
							runID,
							totalCount,
							int(resp.TotalCount),
						)
					}
					if int(resp.TotalCount) > totalCount {
						totalCount = int(resp.TotalCount)
					}
				}

				nextToken := strings.TrimSpace(resp.NextPageToken)
				if nextToken != "" {
					if len(resp.Artifacts) == 0 {
						return fmt.Errorf(
							"artifact download failed for run %s: empty page returned with non-empty nextPageToken %q",
							runID,
							nextToken,
						)
					}
					if seenTokens[nextToken] {
						return fmt.Errorf(
							"artifact download failed for run %s: pagination cycle detected (repeated nextPageToken %q)",
							runID,
							nextToken,
						)
					}
				}

				for idx, artifact := range resp.Artifacts {
					id := strings.TrimSpace(artifact.ArtifactID)
					if id == "" {
						return fmt.Errorf(
							"artifact download failed for run %s: artifact at index %d is missing artifactId",
							runID,
							len(allArtifacts)+idx,
						)
					}
					if seenIDs[id] {
						return fmt.Errorf(
							"artifact download failed for run %s: duplicate artifactId %q across pages",
							runID,
							id,
						)
					}
					seenIDs[id] = true
					artifact.ArtifactID = id
					allArtifacts = append(allArtifacts, artifact)
				}
				pageIndex++

				if nextToken == "" {
					break
				}
				seenTokens[nextToken] = true
				pageToken = nextToken
			}

			expectedTotal := totalCount
			if expectedTotal == 0 {
				expectedTotal = len(allArtifacts)
			}
			incompleteList := totalCount > 0 && len(allArtifacts) < totalCount
			if !allowIncomplete && incompleteList {
				return fmt.Errorf(
					"artifact download failed for run %s: incomplete artifact list (received=%d, totalCount=%d); pass --allow-incomplete to save partial artifacts",
					runID,
					len(allArtifacts),
					totalCount,
				)
			}

			if !allowIncomplete {
				for _, artifact := range allArtifacts {
					if artifact.InlineText == "" && strings.TrimSpace(artifact.AccessURL) == "" {
						return fmt.Errorf(
							"artifact download failed for run %s: artifact %s has neither inline content nor download URL",
							runID,
							artifact.ArtifactID,
						)
					}
				}
			}

			filenames := artifactDownloadFilenames(allArtifacts)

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
			staged := make([]stagedWrite, 0, len(allArtifacts))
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

			downloads := make([]map[string]any, 0, len(allArtifacts))
			skippedCount := 0

			for index, artifact := range allArtifacts {
				filename := filenames[index]
				targetPath, err := resolveFilePath(filepath.Join(absBaseDir, filename), filename)
				if err != nil {
					return err
				}

				var data []byte
				switch {
				case artifact.InlineText != "":
					data = []byte(artifact.InlineText)
				case strings.TrimSpace(artifact.AccessURL) != "":
					downloadCtx, downloadCancel := context.WithTimeout(cmd.Context(), downloadTimeout)
					data, err = downloadURL(downloadCtx, strings.TrimSpace(artifact.AccessURL))
					downloadCancel()
					if err != nil {
						if !allowIncomplete {
							return fmt.Errorf("artifact download failed for run %s (artifact %s): %w", runID, artifact.ArtifactID, err)
						}
						skippedCount++
						_, _ = fmt.Fprintf(cmd.ErrOrStderr(), "warning: skipping inaccessible artifact %s: %v\n", artifact.ArtifactID, err)
						continue
					}
				default:
					if !allowIncomplete {
						return fmt.Errorf(
							"artifact download failed for run %s: artifact %s has neither inline content nor download URL",
							runID,
							artifact.ArtifactID,
						)
					}
					skippedCount++
					_, _ = fmt.Fprintf(cmd.ErrOrStderr(), "warning: skipping artifact %s with no accessible content\n", artifact.ArtifactID)
					continue
				}

				if !allowIncomplete {
					tempPath, err := stageTempFile(absBaseDir, data, 0o644)
					if err != nil {
						return fmt.Errorf("stage artifact %s: %w", filename, err)
					}
					staged = append(staged, stagedWrite{tempPath: tempPath, targetPath: targetPath})
				} else {
					if err := writeFileAtomic(targetPath, data, 0o644); err != nil {
						return fmt.Errorf("write artifact %s: %w", filename, err)
					}
				}

				opts.debugf("artifact download: completed artifact_id=%s filename=%s size_bytes=%d", artifact.ArtifactID, filepath.Base(targetPath), len(data))
				downloads = append(downloads, map[string]any{
					"artifactId": artifact.ArtifactID,
					"taskId":     artifact.TaskID,
					"stepId":     artifact.StepID,
					"mimeType":   artifact.MimeType,
					"path":       targetPath,
					"bytes":      len(data),
				})
			}

			if !allowIncomplete {
				for _, s := range staged {
					if err := os.Rename(s.tempPath, s.targetPath); err != nil {
						return fmt.Errorf("commit artifact %s: %w", filepath.Base(s.targetPath), err)
					}
				}
			}
			committed = true

			complete := !incompleteList && skippedCount == 0
			if !complete {
				_, _ = fmt.Fprintf(
					cmd.ErrOrStderr(),
					"warning: incomplete artifact download for run %s (downloaded=%d, totalCount=%d, skippedCount=%d)\n",
					runID,
					len(downloads),
					expectedTotal,
					skippedCount,
				)
			}

			result := map[string]any{
				"runId":           runID,
				"complete":        complete,
				"totalCount":      expectedTotal,
				"downloadedCount": len(downloads),
				"skippedCount":    skippedCount,
				"downloads":       downloads,
			}
			if opts.output == "json" {
				enc := json.NewEncoder(cmd.OutOrStdout())
				enc.SetIndent("", "  ")
				return enc.Encode(result)
			}

			tw := newTabWriter(cmd.OutOrStdout())
			if _, err := fmt.Fprintln(tw, "artifact_id\ttask_id\tstep_id\tmime_type\tpath\tbytes"); err != nil {
				return err
			}
			for _, item := range downloads {
				if _, err := fmt.Fprintf(tw, "%v\t%v\t%v\t%v\t%v\t%v\n", item["artifactId"], item["taskId"], item["stepId"], item["mimeType"], item["path"], item["bytes"]); err != nil {
					return err
				}
			}
			return tw.Flush()
		},
	}
	cmd.Flags().StringVarP(&outputDir, "output-dir", "d", "", "Directory to save artifacts into")
	cmd.Flags().DurationVar(&downloadTimeout, "download-timeout", 5*time.Minute, "Timeout per individual artifact file download")
	cmd.Flags().BoolVar(&allowIncomplete, "allow-incomplete", false, "Save accessible artifacts even when some artifacts lack accessible content")
	return cmd
}

func artifactDownloadFilenames(artifacts []artifactEntry) []string {
	filenames := make([]string, len(artifacts))
	counts := make(map[string]int, len(artifacts))
	for index, artifact := range artifacts {
		filename := filepath.Base(inferArtifactFilename(artifact))
		if filename == "" || filename == "." || filename == string(filepath.Separator) {
			filename = sanitizeFilenameToken(artifact.ArtifactID)
		}
		filenames[index] = filename
		counts[filename]++
	}

	for index, artifact := range artifacts {
		filename := filenames[index]
		if counts[filename] < 2 {
			continue
		}
		suffix := sanitizeFilenameToken(artifact.ArtifactID)
		if suffix == "" || suffix == "item" && strings.TrimSpace(artifact.ArtifactID) == "" {
			suffix = fmt.Sprintf("item-%d", index+1)
		}
		filenames[index] = appendFilenameSuffix(filename, suffix)
	}
	return filenames
}

func appendFilenameSuffix(filename, suffix string) string {
	extension := filepath.Ext(filename)
	name := strings.TrimSuffix(filename, extension)
	return name + "-" + suffix + extension
}
