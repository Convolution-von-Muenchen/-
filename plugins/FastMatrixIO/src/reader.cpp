#include <bex/bex.h>
#include <algorithm>
#include <charconv>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <exception>
#include <filesystem>
#include <fstream>
#include <limits>
#include <memory>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>

namespace {
namespace fs = std::filesystem;
constexpr auto usage = "A=fastreadmatrix(path, columns=0, workers=4). Numeric whitespace or CSV, no header.";
void check(bool ok, const char* text) {
    if (!ok) throw std::runtime_error(text);
}
using Array = std::unique_ptr<bxArray, decltype(&bxDestroyArray)>;

fs::path pathOf(const bxArray* a) {
    const char* s = nullptr;
    size_t length = 0;
    if (bxIsChar(a) && bxGetM(a)==1 && bxGetNumberOfDimensions(a)==2) {
        s=bxGetCharsRO(a);
        length=bxGetNumberOfElements(a);
    } else if (bxIsString(a) && bxGetNumberOfElements(a)==1) {
        s=bxGetString(a,0);
        length=bxGetStringLength(a,0);
    }
    check(s && length && !std::memchr(s,0,length),"Expected a nonempty path.");
    return fs::u8path(s,s+length);
}
fs::path filename(const bxArray* arg) {
    auto p=pathOf(arg);
    if (p.is_absolute()) return p;
    // Baltamatica's cd need not change the host process directory.
    bxArray* cwd=nullptr;
    int status=bxCallBaltamatica(1,&cwd,0,nullptr,"pwd");
    Array holder(cwd,bxDestroyArray);
    check(!status && cwd,"Cannot resolve working directory. Use an absolute path.");
    return pathOf(cwd)/p;
}
size_t option(const bxArray* a,size_t lo,size_t hi) {
    check(bxIsRealDouble(a) && !bxIsSparse(a) && bxGetNumberOfElements(a)==1,usage);
    double value=*bxGetDoublesRO(a);
    check(value>=lo && value<=hi && value==std::floor(value),usage);
    return size_t(value);
}
struct Row { const char* first; const char* last; size_t line; };
inline bool space(char c) { return c==' ' || c=='\t' || c=='\r'; }
inline bool digit(char c) { return c>='0' && c<='9'; }
[[noreturn]] void bad(size_t line,size_t col,const char* msg) {
    throw std::runtime_error("FastMatrixIO: line "+std::to_string(line)+", field "+
                             std::to_string(col)+": "+msg);
}
// Short integers dominate traffic data. All integers of <=15 digits are exact doubles.
inline double number(const char*& p,const char* end,size_t line,size_t field) {
    bool negative=(*p=='-');
    if (negative || *p=='+') ++p;
    const char* start=p;
    if (p==end || (!digit(*p) && *p!='.')) bad(line,field,"expected a number");
    uint64_t v=0;
    while (p!=end && digit(*p) && p-start<15) v=v*10+unsigned(*p++-'0');
    double x;
    if (p!=start && (p==end || space(*p) || *p==',')) x=double(v);
    else {
        auto parsed=std::from_chars(start,end,x,std::chars_format::general);
        if (parsed.ec!=std::errc() || !std::isfinite(x)) bad(line,field,"invalid or out-of-range number");
        p=parsed.ptr;
    }
    return negative ? -x : x;
}
size_t parse(Row r,bool csv,size_t width,double* dest) {
    auto p=r.first;
    size_t count=0;
    while (p!=r.last) {
        if (width && count==width) bad(r.line,count+1,"too many columns");
        double x=number(p,r.last,r.line,count+1);
        if (dest) dest[count]=x;
        ++count;
        if (p!=r.last && !space(*p) && !(csv && *p==',')) bad(r.line,count,"invalid number suffix");
        while (p!=r.last && space(*p)) ++p;
        if (csv && p!=r.last) {
            if (*p++!=',') bad(r.line,count+1,"expected a comma");
            while (p!=r.last && space(*p)) ++p;
            if (p==r.last) bad(r.line,count+1,"missing value");
        }
    }
    if (width && count!=width) bad(r.line,count+1,"too few columns");
    return count;
}
std::vector<Row> split(const std::string& data) {
    std::vector<Row> rows;
    const char* p=data.data();
    const char* end=p+data.size();
    if (data.size()>=3 && std::memcmp(p,"\xef\xbb\xbf",3)==0) p+=3;
    for (size_t line=1;p<end;++line) {
        auto q=static_cast<const char*>(std::memchr(p,'\n',end-p));
        if (!q) q=end;
        while (p!=q && space(*p)) ++p;
        if (p!=q) rows.push_back({p,q,line});
        if (q==end) break;
        p=q+1;
    }
    return rows;
}
void fill(const std::vector<Row>& rows,size_t cols,bool csv,double* a,size_t workers) {
    const size_t n=rows.size();
    std::vector<std::exception_ptr> errors(workers);
    auto run=[&](size_t id) {
        try {
            // A contiguous row tile avoids strided stores across the entire matrix.
            const size_t tile=std::min(n,std::max<size_t>(1,std::min<size_t>(32,65536/cols)));
            std::vector<double> block(tile*cols);
            size_t end=n*(id+1)/workers;
            for (size_t base=n*id/workers;base<end;base+=tile) {
                const size_t count=std::min(tile,end-base);
                for (size_t i=0;i<count;++i) parse(rows[base+i],csv,cols,block.data()+i*cols);
                for (size_t j=0;j<cols;++j)
                    for (size_t i=0;i<count;++i) a[j*n+base+i]=block[i*cols+j];
            }
        } catch (...) { errors[id]=std::current_exception(); }
    };
    std::vector<std::thread> pool;
    pool.reserve(workers-1);
    try {
        for (size_t k=1;k<workers;++k) pool.emplace_back(run,k);
    } catch (...) {
        for (auto& t:pool) t.join();
        throw;
    }
    run(0);
    for (auto& t:pool) t.join();
    for (auto& err:errors) if (err) std::rethrow_exception(err);
}
bxArray* read(int nrhs,const bxArray* in[]) {
    size_t width=nrhs>1 ? option(in[1],0,2147483647) : 0;
    size_t workers=nrhs>2 ? option(in[2],1,16) : std::clamp(std::thread::hardware_concurrency(),1u,4u);
    auto path=filename(in[0]);
    std::ifstream file(path,std::ios::binary|std::ios::ate);
    check(bool(file),"FastMatrixIO: cannot open input file.");
    std::streamoff bytes=file.tellg();
    check(bytes>=0 && bytes<=2147483647,"FastMatrixIO: invalid file size or file exceeds 2 GiB - 1.");
    std::string data(size_t(bytes),'\0');
    file.seekg(0);
    check(bool(file.read(data.data(),bytes)),"FastMatrixIO: incomplete read.");
    const auto rows=split(data);
    if (rows.empty()) return bxCreateDoubleMatrix(0,width,bxREAL);
    auto first=rows.front();
    bool csv=std::memchr(first.first,',',first.last-first.first)!=nullptr;
    size_t cols=parse(first,csv,width,nullptr);
    check(cols && rows.size() <= ((data.size()+1)/2)/cols,"FastMatrixIO: inconsistent dimensions.");
    Array output(bxCreateDoubleMatrix(rows.size(),cols,bxREAL),bxDestroyArray);
    check(bool(output),"FastMatrixIO: allocation failed.");
    double* ptr=bxGetDoublesRW(output.get());
    check(ptr!=nullptr,"FastMatrixIO: missing output buffer.");
    if (bytes<262144) workers=1;
    fill(rows,cols,csv,ptr,std::min(workers,rows.size()));
    return output.release();
}
void entry(int nlhs,bxArray* out[],int nrhs,const bxArray* in[]) {
    try {
        check(nlhs==1 && nrhs>=1 && nrhs<=3,usage);
        out[0]=read(nrhs,in);
    } catch (const std::exception& e) { bxErrMsgTxt(e.what()); }
      catch (...) { bxErrMsgTxt("FastMatrixIO: unexpected read failure."); }
}
}
extern "C" BEX_EXPORT bexfun_info_t* bxPluginFunctions() {
    static bexfun_info_t functions[]={{"fastreadmatrix",entry,usage},{"",nullptr,nullptr}};
    return functions;
}
