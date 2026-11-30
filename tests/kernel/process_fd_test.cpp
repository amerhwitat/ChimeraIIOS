#include "chimera/process_fd.h"
#include <cassert>
#include <cstdint>
#include <cstring>

int main() {
    assert(koronos_pty_init()==0);
    assert(chimera_process_fd_init()==0);
    uint32_t master=0,slave=0,number=0;
    assert(chimera_process_pty_open_master(41,&master,&number)==0);
    assert(master>=CHIMERA_PROCESS_FD_FIRST_PTY);
    assert(chimera_process_pty_open_slave(41,number,&slave)==-2);
    assert(chimera_process_fd_pty_unlock(41,master,0)==0);
    assert(chimera_process_pty_open_slave(41,number,&slave)==0);
    assert(slave!=master);

    uint32_t handle=0;
    assert(chimera_process_fd_get_pty(41,master,&handle)==0 && handle!=0);
    assert(chimera_process_fd_get_pty(42,master,&handle)==-9);
    const char input[]="hello\n";
    assert(chimera_process_fd_write(41,master,input,sizeof(input)-1)==static_cast<int64_t>(sizeof(input)-1));
    char buffer[64]={};
    assert(chimera_process_fd_read(41,slave,buffer,sizeof(buffer))==static_cast<int64_t>(sizeof(input)-1));
    assert(std::memcmp(buffer,input,sizeof(input)-1)==0);

    // Drain canonical echo from master, then verify slave output returns to it.
    assert(chimera_process_fd_read(41,master,buffer,sizeof(buffer))==static_cast<int64_t>(sizeof(input)-1));
    const char output[]="shell-output";
    assert(chimera_process_fd_write(41,slave,output,sizeof(output)-1)==static_cast<int64_t>(sizeof(output)-1));
    std::memset(buffer,0,sizeof(buffer));
    assert(chimera_process_fd_read(41,master,buffer,sizeof(buffer))==static_cast<int64_t>(sizeof(output)-1));
    assert(std::memcmp(buffer,output,sizeof(output)-1)==0);

    koronos_pty_winsize size{50,140,0,0},actual{};
    assert(chimera_process_fd_set_winsize(41,slave,&size)==0);
    assert(chimera_process_fd_get_winsize(41,master,&actual)==0);
    assert(actual.rows==50 && actual.columns==140);

    assert(chimera_process_fd_close(41,master)==0);
    assert(chimera_process_fd_write(41,slave,output,1)==-32);
    assert(chimera_process_fd_close(41,slave)==0);
    assert(chimera_process_fd_get_pty(41,slave,&handle)==-9);

    assert(chimera_process_pty_open_master(42,&master,&number)==0);
    assert(chimera_process_fd_close_all(42)==1);
    assert(chimera_process_fd_close_all(41)==0);
    return 0;
}
