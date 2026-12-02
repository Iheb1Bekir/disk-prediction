package tn.isima.p01.mr2;

import java.util.LinkedHashMap;
import java.util.Map;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.conf.Configured;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.io.NullWritable;
import org.apache.hadoop.io.Text;
import org.apache.hadoop.mapreduce.Job;
import org.apache.hadoop.mapreduce.lib.input.FileInputFormat;
import org.apache.hadoop.mapreduce.lib.input.TextInputFormat;
import org.apache.hadoop.mapreduce.lib.output.FileOutputFormat;
import org.apache.hadoop.mapreduce.lib.output.LazyOutputFormat;
import org.apache.hadoop.mapreduce.lib.output.MultipleOutputs;
import org.apache.hadoop.mapreduce.lib.output.TextOutputFormat;
import org.apache.hadoop.util.Tool;
import org.apache.hadoop.util.ToolRunner;

import tn.isima.p01.common.CleanedRecord;
import tn.isima.p01.common.CliArgs;
import tn.isima.p01.common.Dates;
import tn.isima.p01.common.DiskDayKey;
import tn.isima.p01.common.JobSupport;
import tn.isima.p01.common.ObservationWritable;

/**
 * MR2 — Temporal features and failure labels.
 * <pre>
 * yarn jar p01-mapreduce-1.0.0-mr2.jar --input MR1_OUT/cleaned --output HDFS_OUT_DIR --period-end 2025-03-31
 *      [--horizon 7] [--attributes a,b] [--reducers N] [--run-id ID] [--dataset-id ID] [--overwrite]
 * outputs: OUT/features/part-r-*, OUT/quality/part-r-*, OUT/_COUNTERS.json, OUT/_SUMMARY.json, *&#47;_HEADER.csv
 * exit: 0 ok, 1 job failed, 2 output exists/bad arguments/input schema mismatch, 3 contract check failed
 * </pre>
 */
public class Mr2Driver extends Configured implements Tool {
    public static final String CONF_ATTRIBUTES = "p01.attributes";
    public static final String CONF_END = "p01.period.end";
    public static final String CONF_HORIZON = "p01.horizon.days";
    public static final String OUT_FEATURES = "features";
    public static final String OUT_QUALITY = "quality";

    public static String featuresHeader(String[] attrs) {
        return "serial_number,obs_date,model," + String.join(",", FeatureCalculator.featureNames(attrs)) + ",label,label_status";
    }

    public static final String QUALITY_HEADER = "serial_number,model,n_obs,first_date,last_date,failure_date,end_status,"
            + "positive,negative,censored_end_of_period,censored_no_follow_up,excluded";

    @Override
    public int run(String[] args) throws Exception {
        CliArgs a;
        String[] attrs;
        int horizon;
        try {
            a = CliArgs.parse(args, new String[] {"input", "output", "attributes", "period-end", "horizon", "reducers",
                "run-id", "dataset-id"}, new String[] {"overwrite"});
            attrs = CliArgs.attributes(a.get("attributes", CliArgs.DEFAULT_ATTRIBUTES));
            Dates.parse(a.require("period-end"));
            horizon = a.getInt("horizon", 7);
            if (horizon < 1) {
                throw new IllegalArgumentException("horizon must be >= 1");
            }
            a.require("input");
            a.require("output");
        } catch (IllegalArgumentException e) {
            System.err.println("ERROR: " + e.getMessage());
            return JobSupport.EXIT_OUTPUT_EXISTS;
        }
        Configuration conf = getConf();
        conf.setStrings(CONF_ATTRIBUTES, attrs);
        conf.set(CONF_END, a.require("period-end"));
        conf.setInt(CONF_HORIZON, horizon);
        String input = a.require("input");
        String header = JobSupport.readFirstLine(conf, new Path(input, "_HEADER.csv"));
        if (header != null && !header.equals(CleanedRecord.header(attrs))) {
            System.err.println("ERROR: MR1 output schema does not match the attributes.\n  found:    " + header
                    + "\n  expected: " + CleanedRecord.header(attrs));
            return JobSupport.EXIT_OUTPUT_EXISTS;
        }
        Path out = new Path(a.require("output"));
        if (!JobSupport.prepareOutput(conf, out, a.has("overwrite"))) {
            return JobSupport.EXIT_OUTPUT_EXISTS;
        }
        String runId = a.get("run-id", "adhoc");
        Job job = Job.getInstance(conf, "P01-MR2 temporal features & 7-day labels [" + runId + "]");
        job.setJarByClass(Mr2Driver.class);
        job.setInputFormatClass(TextInputFormat.class);
        FileInputFormat.addInputPath(job, new Path(input));
        job.setMapperClass(Mr2Mapper.class);
        job.setReducerClass(Mr2Reducer.class);
        job.setMapOutputKeyClass(DiskDayKey.class);
        job.setMapOutputValueClass(ObservationWritable.class);
        job.setPartitionerClass(DiskDayKey.DiskPartitioner.class);
        job.setSortComparatorClass(DiskDayKey.SortComparator.class);
        job.setGroupingComparatorClass(DiskDayKey.GroupingComparator.class);
        job.setNumReduceTasks(a.getInt("reducers", 2));
        job.setOutputKeyClass(NullWritable.class);
        job.setOutputValueClass(Text.class);
        LazyOutputFormat.setOutputFormatClass(job, TextOutputFormat.class);
        MultipleOutputs.addNamedOutput(job, OUT_FEATURES, TextOutputFormat.class, NullWritable.class, Text.class);
        MultipleOutputs.addNamedOutput(job, OUT_QUALITY, TextOutputFormat.class, NullWritable.class, Text.class);
        FileOutputFormat.setOutputPath(job, out);

        long t0 = System.currentTimeMillis();
        boolean ok = job.waitForCompletion(true);
        long elapsed = System.currentTimeMillis() - t0;
        String jobId = String.valueOf(job.getJobID());
        System.out.println("P01_JOB_ID=" + jobId);
        System.out.println("P01_APPLICATION_ID=" + jobId.replace("job_", "application_"));
        if (!ok) {
            System.err.println("ERROR: MR2 job failed: " + job.getStatus().getFailureInfo());
            return 1;
        }
        JobSupport.writeText(conf, new Path(out, OUT_FEATURES + "/_HEADER.csv"), featuresHeader(attrs) + "\n");
        JobSupport.writeText(conf, new Path(out, OUT_QUALITY + "/_HEADER.csv"), QUALITY_HEADER + "\n");
        Map<String, String> meta = new LinkedHashMap<String, String>();
        meta.put("job", "MR2");
        meta.put("job_id", jobId);
        meta.put("run_id", runId);
        meta.put("dataset_id", a.get("dataset-id", ""));
        meta.put("input", input);
        meta.put("output", out.toString());
        meta.put("attributes", String.join(",", attrs));
        meta.put("period_end", a.require("period-end"));
        meta.put("horizon_days", String.valueOf(horizon));
        meta.put("reducers", String.valueOf(job.getNumReduceTasks()));
        meta.put("elapsed_ms", String.valueOf(elapsed));
        JobSupport.writeText(conf, new Path(out, "_COUNTERS.json"), JobSupport.countersJson(job, meta));

        StringBuilder s = new StringBuilder("{\n  \"run_id\": ").append(JobSupport.q(runId))
                .append(",\n  \"horizon_days\": ").append(horizon).append(",\n  \"label_status\": {");
        boolean first = true;
        long positive = 0;
        long negative = 0;
        for (LabelCalculator.Status st : LabelCalculator.Status.values()) {
            long v = JobSupport.counter(job, Mr2Reducer.G_LABEL, st.name());
            if (st == LabelCalculator.Status.POSITIVE) {
                positive = v;
            } else if (st == LabelCalculator.Status.NEGATIVE) {
                negative = v;
            }
            s.append(first ? "" : ",").append("\n    ").append(JobSupport.q(st.name())).append(": ").append(v);
            first = false;
        }
        s.append("\n  },\n  \"feature_rows\": ").append(JobSupport.counter(job, Mr2Counter.FEATURE_ROWS))
                .append(",\n  \"labeled_rows\": ").append(JobSupport.counter(job, Mr2Counter.LABELED_ROWS))
                .append(",\n  \"positive_rate_labeled\": ")
                .append(positive + negative > 0 ? String.format(java.util.Locale.ROOT, "%.6f", (double) positive / (positive + negative)) : "null")
                .append(",\n  \"disks\": ").append(JobSupport.counter(job, Mr2Counter.DISKS))
                .append(",\n  \"disks_failed\": ").append(JobSupport.counter(job, Mr2Counter.DISKS_FAILED))
                .append(",\n  \"disks_disappeared_without_failure\": ").append(JobSupport.counter(job, Mr2Counter.DISKS_DISAPPEARED))
                .append(",\n  \"disks_active_at_end\": ").append(JobSupport.counter(job, Mr2Counter.DISKS_ACTIVE_AT_END))
                .append("\n}\n");
        JobSupport.writeText(conf, new Path(out, "_SUMMARY.json"), s.toString());
        long violations = JobSupport.counter(job, Mr2Counter.ORDER_VIOLATIONS);
        long bad = JobSupport.counter(job, Mr2Counter.BAD_INPUT_LINES);
        System.out.println("P01_MR2_SUMMARY features=" + JobSupport.counter(job, Mr2Counter.FEATURE_ROWS)
                + " positive=" + positive + " negative=" + negative + " disks=" + JobSupport.counter(job, Mr2Counter.DISKS)
                + " bad_input=" + bad + " order_violations=" + violations + " elapsed_ms=" + elapsed);
        if (violations != 0 || bad != 0) {
            System.err.println("ERROR: MR2 contract check failed (order violations or unreadable MR1 records)");
            return JobSupport.EXIT_CHECK_FAILED;
        }
        return 0;
    }

    public static void main(String[] args) throws Exception {
        System.exit(ToolRunner.run(new Configuration(), new Mr2Driver(), args));
    }
}
