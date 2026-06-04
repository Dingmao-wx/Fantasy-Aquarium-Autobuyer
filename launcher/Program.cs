using System.Diagnostics;
using System.Text;
using System.Windows.Forms;

static string Quote(string value)
{
    return "\"" + value.Replace("\"", "\\\"") + "\"";
}

static string? FindGuiScript(string exeDirectory)
{
    string[] candidates =
    [
        Path.Combine(exeDirectory, "gui.py"),
        Path.Combine(Environment.CurrentDirectory, "gui.py"),
        Path.Combine(Directory.GetParent(exeDirectory)?.FullName ?? exeDirectory, "gui.py"),
    ];

    return candidates.FirstOrDefault(File.Exists);
}

static bool TryStartPython(string executable, string arguments, string workingDirectory)
{
    try
    {
        Process.Start(new ProcessStartInfo
        {
            FileName = executable,
            Arguments = arguments,
            WorkingDirectory = workingDirectory,
            UseShellExecute = false,
            CreateNoWindow = true,
            WindowStyle = ProcessWindowStyle.Hidden,
        });
        return true;
    }
    catch
    {
        return false;
    }
}

string exeDirectory = AppContext.BaseDirectory;
string? guiScript = FindGuiScript(exeDirectory);

if (guiScript is null)
{
    MessageBox.Show(
        "未找到 gui.py。\n\n请把本启动器放在 FantasyFish 项目目录中，和 gui.py 放在同一个文件夹。",
        "Fantasy Aquarium Autobuyer",
        MessageBoxButtons.OK,
        MessageBoxIcon.Error);
    return;
}

string projectDirectory = Path.GetDirectoryName(guiScript) ?? exeDirectory;
var attempts = new (string Executable, string Arguments)[]
{
    ("pythonw.exe", Quote(guiScript)),
    ("pyw.exe", "-3 " + Quote(guiScript)),
    ("python.exe", Quote(guiScript)),
    ("py.exe", "-3 " + Quote(guiScript)),
};

foreach (var attempt in attempts)
{
    if (TryStartPython(attempt.Executable, attempt.Arguments, projectDirectory))
    {
        return;
    }
}

var message = new StringBuilder();
message.AppendLine("无法启动 Python。");
message.AppendLine();
message.AppendLine("请确认已安装 Python，并且 pythonw.exe、python.exe 或 py.exe 可在 PATH 中找到。");
message.AppendLine();
message.AppendLine("你也可以手动运行：");
message.AppendLine("python gui.py");

MessageBox.Show(
    message.ToString(),
    "Fantasy Aquarium Autobuyer",
    MessageBoxButtons.OK,
    MessageBoxIcon.Error);
