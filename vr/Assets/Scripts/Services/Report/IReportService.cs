using System.Threading.Tasks;
using App.Core;

public interface IReportService
{
    Task<ReportListItem[]> GetListAsync(string companyId, string jobId);
    Task<ReportDetailDto> GetDetailAsync(string reportId);
    Task DeleteAsync(string reportId);
}
