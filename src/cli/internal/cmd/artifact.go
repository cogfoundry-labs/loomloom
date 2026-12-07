package cmd

import (
	"context"
	"encoding/json"
	"fmt"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"time"

	"github.com/spf13/cobra"
)

func newArtifactCmd(opts *rootOptions) *cobra.Command {
	cmd := &cobra.Command{
		Use:   "artifact",
		Short: "List and download run artifacts",
	}

	cmd.AddCommand(
		newArtifactListCmd(opts),
		newArtifactDownloadCmd(opts),
	)
	return cmd
}

func newArtifactListCmd(opts *rootOptions) *cobra.Command {
	var pageSize int
	var pageToken string

	cmd := &cobra.Command{
		Use:   "list <run-id>",
		Short: "List artifacts for one run",
		Args:  cobra.ExactArgs(1),
		RunE: func(cmd *cobra.Command, args []string) error {
			httpClient, err := newHTTPClient(opts)
			if err != nil {
				return err
			}
			ctx, cancel := context.WithTimeout(cmd.Context(), opts.timeout)
			defer cancel()

			query := url.Values{}
			if pageSize > 0 {
				query.Set("pageSize", fmt.Sprintf("%d", pageSize))
			}

			if pageToken != "" {
				query.Set("pageToken", pageToken)
			}
			var resp listRunArtifactsResponse
			if err := httpClient.GetJSONWithQuery(ctx, "/users/me/runs/"+args[0]+"/artifacts", query, &resp); err != nil {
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
	cmd.Flags().StringVar(&pageToken, "page-token", "", "Continuation token from the previous page")
	return cmd
}

func newArtifactDownloadCmd(opts *rootOptions) *cobra.Command {
	var (
		outputDir       string
		downloadTimeout time.Duration
	)

	cmd := &cobra.Command{
		Use:   "download <run-id>",
		Short: "Download accessible artifacts for one run",
		Args:  cobra.ExactArgs(1),
		RunE: func(cmd *cobra.Command, args []string) error {
			httpClient, err := newHTTPClient(opts)
			if err != nil {
				return err
			}

			baseDir := outputDir
			if baseDir == "" {
				baseDir = "artifacts-" + args[0]
			}

			downloads := make([]map[string]any, 0)
			artifacts := make([]artifactEntry, 0)
			seenArtifacts := make(map[string]bool)
			seenTokens := make(map[string]bool)
			pageToken := ""
			totalCount := 0
			for {
				query := url.Values{"pageSize": {"200"}}
				if pageToken != "" {
					query.Set("pageToken", pageToken)
				}
				ctx, cancel := context.WithTimeout(cmd.Context(), opts.timeout)
				var page listRunArtifactsResponse
				err := httpClient.GetJSONWithQuery(ctx, "/users/me/runs/"+args[0]+"/artifacts", query, &page)
				cancel()
				if err != nil {
					return fmt.Errorf("artifact listing incomplete after %d items: %w", len(artifacts), err)
				}
				if page.TotalCount > totalCount {
					totalCount = page.TotalCount
				}
				for _, artifact := range page.Artifacts {
					if artifact.ArtifactID == "" {
						return fmt.Errorf("artifact listing contains an item without an ID")
					}
					if !seenArtifacts[artifact.ArtifactID] {
						artifacts = append(artifacts, artifact)
						seenArtifacts[artifact.ArtifactID] = true
					}
				}
				if page.NextPageToken == "" {
					break
				}
				if seenTokens[page.NextPageToken] {
					return fmt.Errorf("artifact listing returned a repeated continuation token")
				}
				seenTokens[page.NextPageToken] = true
				pageToken = page.NextPageToken
			}
			if len(artifacts) < totalCount {
				return fmt.Errorf("artifact listing incomplete: received %d of %d items", len(artifacts), totalCount)
			}

			filenames := artifactDownloadFilenames(artifacts)
			for index, artifact := range artifacts {
				filename := filenames[index]
				targetPath, err := resolveFilePath(filepath.Join(baseDir, filename), filename)
				if err != nil {
					return err
				}

				var data []byte
				switch {
				case artifact.InlineText != "":
					data = []byte(artifact.InlineText)
				case artifact.AccessURL != "":
					downloadCtx, downloadCancel := context.WithTimeout(cmd.Context(), downloadTimeout)
					data, err = downloadURL(downloadCtx, artifact.AccessURL)
					downloadCancel()
					if err != nil {
						return err
					}
				default:
					continue
				}

				if err := os.WriteFile(targetPath, data, 0o644); err != nil {
					return err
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

			result := map[string]any{
				"runId":           args[0],
				"downloads":       downloads,
				"totalCount":      len(artifacts),
				"downloadedCount": len(downloads),
				"skippedCount":    len(artifacts) - len(downloads),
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
			if skipped := len(artifacts) - len(downloads); skipped > 0 {
				fmt.Fprintf(cmd.ErrOrStderr(), "%d artifacts skipped: no accessible content\n", skipped)
			}
			return tw.Flush()
		},
	}
	cmd.Flags().StringVarP(&outputDir, "output-dir", "d", "", "Directory to save artifacts into")
	cmd.Flags().DurationVar(&downloadTimeout, "download-timeout", 5*time.Minute, "Timeout per individual artifact file download")
	return cmd
}

func artifactDownloadFilenames(artifacts []artifactEntry) []string {
	filenames := make([]string, len(artifacts))
	counts := make(map[string]int, len(artifacts))
	for index, artifact := range artifacts {
		filename := inferArtifactFilename(artifact)
		filenames[index] = filename
		counts[filename]++
	}

	for index, artifact := range artifacts {
		filename := filenames[index]
		if counts[filename] < 2 {
			continue
		}
		suffix := url.PathEscape(strings.TrimSpace(artifact.ArtifactID))
		if suffix == "" {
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
