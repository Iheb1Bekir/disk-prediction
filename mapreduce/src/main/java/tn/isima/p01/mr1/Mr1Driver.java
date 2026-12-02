package tn.isima.p01.mr1;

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
 * MR1 — SMART profiling and validation.
 * <pre>
 * yarn jar p01-mapreduce-1.0.0-mr1.jar [-D generic options] --input HDFS_RAW_DIR --output HDFS_OUT_DIR
 *      --period-start 2025-01-01 --period-end 2025-03-31 [--attributes a,b] [--models m1,m2|*] [--reducers N]
 *      [--run-id ID] [--dataset-id ID] [--overwrite]
 * outputs: OUT/cleaned/part-r-*, OUT/profiles/part-r-*, OUT/rejected/part-{m,r}-*, OUT/_COUNTERS.json, *&#47;_HEADER.*
 * exit: 0 ok, 1 job failed, 2 output exists/bad arguments, 3 contract check failed
 * </pre>
 */
public class Mr1Driver extends Configured implements Tool {
    public static final String CONF_ATTRIBUTES = "p01.attributes";
    public static final String CONF_MODELS = "p01.models";
    public static final String CONF_START = "p01.period.start";
    public static final String CONF_END = "p01.period.end";
    public static final String OUT_CLEANED = "cleaned";
    public static final String OUT_PROFILES = "profiles";
    public static final String OUT_REJECTED = "rejected";
    public static final String DEFAULT_ATTRIBUTES = CliArgs.DEFAULT_ATTRIBUTES;

    @Override
    public int run(String[] args) throws Exception {
        CliArgs a;
        String[] attrs;
        try {
            a = CliArgs.parse(args, new String[] {"input", "output", "attributes", "models", "period-start",
                "period-end", "reducers", "run-id", "dataset-id"}, new String[] {"overwrite"});
            attrs = CliArgs.attributes(a.get("attributes", DEFAULT_ATTRIBUTES));
            Dates.parse(a.require("period-start"));
            Dates.parse(a.require("period-end"));
            a.require("input");
            a.require("output");
        } catch (IllegalArgumentException e) {
            System.err.println("ERROR: " + e.getMessage());
            return JobSupport.EXIT_OUTPUT_EXISTS;
        }
        Configuration conf = getConf();
        conf.setStrings(CONF_ATTRIBUTES, attrs);
        conf.set(CONF_MODELS, a.get("models", "*"));
        conf.set(CONF_START, a.require("period-start"));
        conf.set(CONF_END, a.require("period-end"));
        Path out = new Path(a.require("output"));
        if (!JobSupport.prepareOutput(conf, out, a.has("overwrite"))) {
            return JobSupport.EXIT_OUTPUT_EXISTS;
        }
        String runId = a.get("run-id", "adhoc");
        Job job = Job.getInstance(conf, "P01-MR1 SMART profiling & validation [" + runId + "]");
        job.setJarByClass(Mr1Driver.class);
        job.setInputFormatClass(TextInputFormat.class);
        for (String in : a.require("input").split(",")) {
            FileInputFormat.addInputPath(job, new Path(in.trim()));
        }
        job.setMapperClass(Mr1Mapper.class);
        job.setReducerClass(Mr1Reducer.class);
        job.setMapOutputKeyClass(DiskDayKey.class);
        job.setMapOutputValueClass(ObservationWritable.class);
        job.setPartitionerClass(DiskDayKey.DiskPartitioner.class);
        job.setSortComparatorClass(DiskDayKey.SortComparator.class);
        job.setGroupingComparatorClass(DiskDayKey.GroupingComparator.class);
        // no combiner: duplicate resolution and profiles need all records of a disk (not associative per split)
        job.setNumReduceTasks(a.getInt("reducers", 2));
        job.setOutputKeyClass(NullWritable.class);
        job.setOutputValueClass(Text.class);
        LazyOutputFormat.setOutputFormatClass(job, TextOutputFormat.class);
        MultipleOutputs.addNamedOutput(job, OUT_CLEANED, TextOutputFormat.class, NullWritable.class, Text.class);
        MultipleOutputs.addNamedOutput(job, OUT_PROFILES, TextOutputFormat.class, NullWritable.class, Text.class);
        MultipleOutputs.addNamedOutput(job, OUT_REJECTED, TextOutputFormat.class, NullWritable.class, Text.class);
        MultipleOutputs.setCountersEnabled(job, true);
        FileOutputFormat.setOutputPath(job, out);

        long t0 = System.currentTimeMillis();
        boolean ok = job.waitForCompletion(true);
        long elapsed = System.currentTimeMillis() - t0;
        String jobId = String.valueOf(job.getJobID());
        System.out.println("P01_JOB_ID=" + jobId);
        System.out.println("P01_APPLICATION_ID=" + jobId.replace("job_", "application_"));
        if (!ok) {
            System.err.println("ERROR: MR1 job failed: " + job.getStatus().getFailureInfo());
            return 1;
        }
        JobSupport.writeText(conf, new Path(out, OUT_CLEANED + "/_HEADER.csv"), CleanedRecord.header(attrs) + "\n");
        JobSupport.writeText(conf, new Path(out, OUT_PROFILES + "/_HEADER.csv"), DiskProfile.header(attrs) + "\n");
        JobSupport.writeText(conf, new Path(out, OUT_REJECTED + "/_HEADER.tsv"),
                "reason\tsource_file\tsource_offset\tdetail\trecord\n");
        Map<String, String> meta = new LinkedHashMap<String, String>();
        meta.put("job", "MR1");
        meta.put("job_id", jobId);
        meta.put("run_id", runId);
        meta.put("dataset_id", a.get("dataset-id", ""));
        meta.put("input", a.require("input"));
        meta.put("output", out.toString());
        meta.put("attributes", String.join(",", attrs));
        meta.put("models", a.get("models", "*"));
        meta.put("period", a.require("period-start") + ".." + a.require("period-end"));
        meta.put("reducers", String.valueOf(job.getNumReduceTasks()));
        meta.put("elapsed_ms", String.valueOf(elapsed));
        String json = JobSupport.countersJson(job, meta);
        JobSupport.writeText(conf, new Path(out, "_COUNTERS.json"), json);
        long violations = JobSupport.counter(job, Mr1Counter.ORDER_VIOLATIONS);
        System.out.println("P01_MR1_SUMMARY valid=" + JobSupport.counter(job, Mr1Counter.VALID_RECORDS)
                + " rejected=" + JobSupport.counter(job, Mr1Counter.REJECTED_RECORDS)
                + " cleaned=" + JobSupport.counter(job, Mr1Counter.CLEANED_RECORDS)
                + " duplicates_dropped=" + JobSupport.counter(job, Mr1Counter.DUPLICATE_RECORDS_DROPPED)
                + " disks=" + JobSupport.counter(job, Mr1Counter.DISKS)
                + " order_violations=" + violations + " elapsed_ms=" + elapsed);
        if (violations != 0) {
            System.err.println("ERROR: chronological order violated in the reducer input");
            return JobSupport.EXIT_CHECK_FAILED;
        }
        return 0;
    }

    public static void main(String[] args) throws Exception {
        System.exit(ToolRunner.run(new Configuration(), new Mr1Driver(), args));
    }
}
